"""Lower a pinned parametric specification through the native edit APIs."""
from copy import copy
from hashlib import sha256
import json
from pathlib import Path
from types import MappingProxyType

from .activity_factory import extract_template, insert_activity
from .editing import patch_xml
from .errors import EngineError
from .flow_analysis import analyze_native_availability
from .flow_edit import (insert_flow_step, insert_flow_decision, insert_progressive_decisions,
                        move_sequence_activity, remove_sequence_activity, replace_native_activity)
from .flow_layout import organize_flowchart, inspect_layout
from .native_declarations import apply_declaration
from .package import Package
from .localization import DEFAULT_LANGUAGE, localize_members, rename_flow_name
from .specification import expand_operations, validate_specification
from .validation import validate_package
from .xml_index import XAML, XmlDocument, local


def _digest(data):
    return sha256(data).hexdigest()


def _member(package):
    members = [name for name in package.entries if name.lower().endswith('.xaml')]
    if len(members) != 1:
        raise EngineError('Parametric compilation requires exactly one workflow per package')
    return members[0]


def _pinned(root, item):
    path = Path(item['path'])
    package = Package.read(root/path)
    if package.source_sha256 != item['sha256']:
        raise EngineError(f'SHA-256 mismatch for {item["path"]}: expected {item["sha256"]}, found {package.source_sha256}')
    return package


def _updated(package, updates):
    candidate = copy(package)
    candidate.entries = MappingProxyType({**package.entries, **updates})
    return candidate


def _check(package, stage):
    report = validate_package(package)
    if not report['valid']:
        errors = [f'{d["code"]} {d["member"]} {d["path"]}: {d["message"]}'
                  for d in report['diagnostics'] if d['severity'] == 'error']
        raise EngineError(f'{stage} structural validation failed: '+ '; '.join(errors[:8]))
    return report


def _activity_fields(action):
    return {key: action[key] for key in ('properties', 'arguments', 'identifiers') if key in action}


def _patch(entries, operation):
    member = operation['member']
    if member not in entries:
        raise EngineError(f'Package member not found: {member}')
    data = entries[member]
    doc = XmlDocument(data)
    node = doc.by_path.get(operation['path'])
    attribute = local(operation.get('attribute', ''))
    structural = {'Positioning', 'CreationType', 'VariableType', 'Type', 'DataType', 'TypeInfo'}
    if attribute in structural or attribute.startswith('Subassembly.'):
        raise EngineError('Patch cannot change a native type discriminator or declared input default')
    parent = doc.by_path.get(node.parent) if node else None
    if (member.lower().endswith('.atc') and parent and local(parent.tag) == 'Params'):
        raise EngineError('Use set_default for synchronized ATC parameter changes')
    patch = {k: v for k, v in operation.items() if k not in ('op', 'member')}
    return {member: patch_xml(data, [patch])}


def _native_action(action, templates, documents, *, raw=False):
    package_name, path, _ = templates[action['template']]
    doc = documents[package_name]
    exemplar = (doc.buffer, path) if raw else (doc, doc.by_path[path])
    return {'activity_exemplar': exemplar, **_activity_fields(action)}


def _check_activity_contract(op, template):
    if op == 'surface_query' and (template.kind not in ('CreateAuxPoint', 'CreatePoint') or
                                  template.positioning not in ('DeltaXOnSurface', 'SlopeToSurface')):
        raise EngineError('surface_query requires an observed point positioned on a surface')
    if op == 'intersection' and template.kind != 'AuxIntersection':
        raise EngineError('intersection requires an observed AuxIntersection template')


def _availability(data, chart):
    doc = XmlDocument(data)
    key = '{'+XAML+'}Name'
    return [{**d, 'node': doc.by_path[d['path']].attributes.get(key, d['path'])}
            for d in analyze_native_availability(data, chart)]


def _diagnostic_key(diagnostic):
    return tuple(diagnostic[k] for k in ('code', 'node', 'kind', 'target'))


def compile_specification(spec, directory):
    """Build and validate all replacement members in memory."""
    dependency_order = validate_specification(spec)
    directory = Path(directory)
    pins = {'base': spec['base'], **spec.get('sources', {})}
    packages = {name: _pinned(directory, pin) for name, pin in pins.items()}
    base = packages['base']
    base_report = _check(base, 'Base')
    member = _member(base)
    documents = {name: XmlDocument(package.entries[_member(package)]) for name, package in packages.items()}
    templates = {}
    for alias, model in spec.get('templates', {}).items():
        package_name, path = model['package'], model['path']
        doc = documents[package_name]
        node = doc.by_path.get(path)
        if node is None or not doc.editable:
            raise EngineError(f'Template {alias} requires an existing node in UTF-8 native XAML')
        templates[alias] = (package_name, path, node)
    extracted = {}

    def template(alias):
        if alias not in extracted:
            package_name, path, _ = templates[alias]
            extracted[alias] = extract_template(packages[package_name], path)
        return extracted[alias]

    current = base
    history = []
    charts = {}
    for index, operation in enumerate(expand_operations(spec['operations']), 1):
        op = operation['op']
        data = current.entries[member]
        record = {'index': index, 'operation': operation}
        try:
            if op == 'patch':
                updates = _patch(current.entries, operation)
            elif op in ('declare', 'set_default'):
                model = None
                if 'template' in operation:
                    source, _, node = templates[operation['template']]
                    model = documents[source], node
                updates = apply_declaration(current.entries, member, operation, model)
            elif op == 'remove_sequence_activity':
                updates = {member: remove_sequence_activity(data, operation['activity_id'])}
            elif op == 'replace_native_activity':
                action = operation['activity']
                template(action['template'])
                updates = {member: replace_native_activity(data, operation['activity_id'],
                                                           _native_action(action, templates, documents))}
            elif op == 'move_sequence_activity':
                alias = operation['sequence_template']
                if alias not in templates:
                    raise EngineError(f'Unknown Sequence template {alias}')
                owner, _, node = templates[alias]
                updates = {member: move_sequence_activity(data, operation['activity_id'], operation['after'],
                                                          documents[owner], node, operation['display_name'],
                                                          retarget_mark=operation.get('retarget_mark', False))}
            elif op == 'activity':
                action = operation['activity']
                rendered = insert_activity(current, template(action['template']), operation['sequence'],
                                           **_activity_fields(action))
                record['assigned'] = rendered['assigned']
                updates = {member: rendered['bytes']}
            elif op == 'rename_flow_name':
                updates = {member: rename_flow_name(data, operation['chart'], operation['path'],
                                                   operation['expected'], operation['name'])}
            elif op == 'layout':
                chart = operation['chart']
                edited = organize_flowchart(data, chart, nodes=operation.get('nodes'))
                record['visual_diagnostics'] = list(inspect_layout(edited, chart).diagnostics)
                updates = {member: edited}
            else:
                chart = operation['chart']
                if chart not in charts:
                    charts[chart] = _availability(data, chart)
                model = operation['models']
                exemplar_data = documents[model['package']].buffer
                flow = (data, chart, operation['source'], operation['edge'], exemplar_data, model['chart'])
                if op in ('step', 'surface_query', 'intersection'):
                    action = operation['activity']
                    _check_activity_contract(op, template(action['template']))
                    edited = insert_flow_step(*flow, model['step'], **_native_action(action, templates, documents, raw=True))
                elif op == 'decision':
                    yes, no = operation['true'], operation['false']
                    for action in (yes, no):
                        template(action['template'])
                    edited = insert_flow_decision(*flow, model['decision'], operation['condition'],
                                                  model['step'], model['step'],
                                                  true_action=_native_action(yes, templates, documents),
                                                  false_action=_native_action(no, templates, documents))
                else:
                    candidates = operation['candidates']
                    fallback = operation['fallback']

                    def prepared(action):
                        template(action['template'])
                        return _native_action(action, templates, documents)

                    preparations = [[prepared(action) for action in case.get('prepare', [])]
                                    for case in candidates]
                    preparations[0][:0] = [prepared(action) for action in operation.get('prepare', [])]
                    native = documents[model['package']]
                    shell = native.by_path.get(model.get('sequence'))
                    def group(items):
                        if shell is None:
                            raise EngineError('Grouped activities require models.sequence')
                        labels = [item.get('properties', {}).get('DisplayName') for item in items]
                        return {'group': (native, shell, items, next((label for label in labels if label), None))}

                    successes = [group([prepared(action) for action in case['success']])
                                 if isinstance(case['success'], list) else prepared(case['success'])
                                 for case in candidates]
                    if shell is not None:
                        preparations = [[group(items)] if items else [] for items in preparations]
                    guarded = []
                    for case in candidates:
                        guard = case.get('guard')
                        if guard is None:
                            guarded.append(None)
                            continue
                        guarded.append((guard['condition'], group([prepared(a) for a in guard['prepare']]),
                                        {k:guard[k] for k in ('display_name','true_label','false_label') if k in guard}))
                    edited = insert_progressive_decisions(
                        *flow, model['decision'], model['step'],
                        [(case['condition'], None) for case in candidates],
                        decision_labels=[{k:case[k] for k in ('display_name','true_label','false_label') if k in case}
                                         for case in candidates],
                        actions=successes,
                        fallback_action=prepared(fallback),
                        preparations=preparations, fallback_target=operation.get('fallback_target'), guards=guarded,
                        success_via=operation.get('success_via'))
                updates = {member: edited}
            record['edited_members'] = sorted(name for name, content in updates.items()
                                              if content != current.entries[name])
            current = _updated(current, updates)
            history.append(record)
        except EngineError as exc:
            raise EngineError(f'Operation {index} ({op}): {exc}') from exc

    language = spec.get('language', DEFAULT_LANGUAGE)
    translations = spec.get('translations', {}).get(language, {})
    localized, localization = localize_members(current.entries, translations)
    current = _updated(current, localized)
    report = _check(current, 'Generated package')
    analysis = []
    for chart, initial in charts.items():
        before = set(map(_diagnostic_key, initial))
        diagnostics = _availability(current.entries[member], chart)
        new = [d for d in diagnostics if _diagnostic_key(d) not in before]
        if missing := [d for d in new if d['code'] == 'REFERENCE_MISSING']:
            raise EngineError(f'Generated Flowchart has missing typed references in {chart}: {missing[:8]}')
        analysis.append({'chart': chart, 'baseline': initial, 'diagnostics': diagnostics, 'introduced': new})

    replacements = {name: content for name, content in current.entries.items() if content != base.entries[name]}
    provenance = {alias: {'package': name, 'source_sha256': packages[name].source_sha256,
                          'member': _member(packages[name]), 'path': path,
                          'fragment_sha256': _digest(documents[name].buffer[node.start:node.end])}
                  for alias, (name, path, node) in templates.items()}
    canonical = json.dumps(spec, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)
    return base, replacements, {
        'schema_version': 1, 'specification_sha256': _digest(canonical.encode()),
        'sources': {name: package.source_sha256 for name, package in packages.items()},
        'templates': provenance, 'operations': history, 'dependency_order': dependency_order,
        'language': language, 'localization': localization,
        'path_analysis': analysis, 'base_validation': base_report,
        'validation': {key: value for key, value in report.items() if key != 'source_sha256'},
        'member_changes': {name: {'before': _digest(base.entries[name]), 'after': _digest(data)}
                           for name, data in replacements.items()},
        'retained_compiled_members': {name: _digest(value) for name, value in base.entries.items()
                                      if name.lower().endswith('.dll') and name not in replacements},
    }


def generate_specification(spec, directory, output):
    base, replacements, report = compile_specification(spec, directory)
    path = base.repack(output, replacements)
    result = Package.read(path)
    return {**report, 'output': str(path), 'output_sha256': result.source_sha256}
