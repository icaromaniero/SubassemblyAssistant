"""Edit observed presentation fields only. Flow identity changes are separate."""
from collections import defaultdict
import re

from .editing import patch_xml
from .errors import EngineError
from .flow_edit import _apply, _value
from .flow_graph import MARKUP_REFERENCE, read_graph
from .inventory import reference_records, scope
from .xml_index import SAC, XAML, XmlDocument, local

DEFAULT_LANGUAGE = 'pt-BR'
X = '{'+XAML+'}'
WF_ENGINE = '{clr-namespace:Autodesk.SubassemblyComposer.WorkflowEngine;assembly=Subassembly.WorkflowEngine}'
REPORT_NAMESPACES = ('{'+SAC+'}', '{clr-namespace:Autodesk.SubassemblyComposer.API;assembly=Subassembly.WorkflowEngine}')


def _one(matches, label):
    if len(matches) != 1:
        raise EngineError(f'Expected one native {label}, found {len(matches)}')
    return matches[0]


def localize_members(entries, translations):
    """Apply explicit label dictionaries and prove byte preservation outside label spans."""
    documents = {name: XmlDocument(data) for name, data in entries.items()
                 if name.lower().endswith(('.xaml', '.atc', '.emd', '.pvd', '.cdmd'))}
    pending = defaultdict(dict)
    members = [(name, doc) for name, doc in documents.items() if name.lower().endswith('.xaml')]
    if not translations:
        return {}, {'changes': [], 'nontranslated_bytes_preserved': True}
    member, xaml = _one(members, 'XAML workflow')

    def label(name, node, attribute, value):
        old = node.attributes.get(attribute)
        if old is None or old.lstrip().startswith(('[', '{')) or value.lstrip().startswith(('[', '{')):
            raise EngineError(f'Literal {attribute} required for localization at {name}:{node.path}')
        key = node.path, attribute
        existing = pending[name].get(key)
        if existing and existing['value'] != value:
            raise EngineError(f'Conflicting localization for {name}:{node.path} {attribute}')
        if value != old:
            pending[name][key] = dict(path=node.path, attribute=attribute, expected=old, value=value)
        return True

    atc_params = defaultdict(list)
    for name, doc in documents.items():
        if name.lower().endswith('.atc'):
            for node in doc.nodes:
                if node.parent and local(doc.by_path[node.parent].tag) == 'Params':
                    atc_params[local(node.tag)].append((name, doc, node))

    for identifier, fields in translations.get('inputs', {}).items():
        declaration = _one([n for n in xaml.nodes if n.tag == X+'Property' and n.attributes.get('Name') == identifier],
                           f'x:Property {identifier}')
        for key, value in fields.items():
            attribute = {'display_name': 'DisplayName', 'description': 'Description'}[key]
            native_tag = WF_ENGINE+attribute+'2Attribute'
            candidates = [(member, n) for n in xaml.nodes if n.tag == native_tag and n.path.startswith(declaration.path+'/')]
            candidates.extend((name, node) for name, _, node in atc_params[identifier] if attribute in node.attributes)
            for name, doc in documents.items():
                if name.lower().endswith(('.pvd', '.emd', '.cdmd')):
                    candidates.extend((name, n) for n in doc.nodes if local(n.tag) in ('Parameter','Target','Param')
                                      and n.attributes.get('Name') == identifier and attribute in n.attributes)
            if not candidates:
                raise EngineError(f'No observed {attribute} field for input {identifier}')
            for name, node in candidates:
                label(name, node, attribute, value)

    for table, field in (('activities', 'DisplayName'), ('messages', 'Message')):
        for identifier, value in translations.get(table, {}).items():
            node = _one([n for n in xaml.nodes if n.attributes.get('ActivityId') == identifier],
                        f'ActivityId {identifier}')
            if table == 'messages' and node.tag not in {ns+'CustomErrorReportActivity' for ns in REPORT_NAMESPACES}:
                raise EngineError('Message localization requires a native CustomErrorReportActivity')
            label(member, node, field, value)

    for item in translations.get('enums', ()):
        param, option = item['parameter'], item['option']
        if param.casefold() == 'side':
            raise EngineError('Enum localization is limited to custom options')
        candidates = [(name, n) for name, doc, node in atc_params[param] for n in doc.nodes
                      if n.parent and doc.by_path[n.parent].parent == node.path
                      and local(doc.by_path[n.parent].tag) == 'Enum' and local(n.tag) == option]
        if group := item.get('group'):
            emd_candidates = []
            for name, doc in documents.items():
                if name.lower().endswith('.emd'):
                    groups = [n for n in doc.nodes if local(n.tag) == 'EnumGroup'
                              and n.attributes.get('Name') == group]
                    for root in groups:
                        emd_candidates.extend((name, n) for n in doc.nodes if n.path.startswith(root.path+'/')
                                              and local(n.tag) == 'EnumItem' and n.attributes.get('Name') == option
                                              and 'DisplayName' in n.attributes)
            candidates.append(_one(emd_candidates, f'EMD option {group}.{option}'))
        if not candidates:
            raise EngineError(f'No observed display field for enum {param}.{option}')
        for name, node in candidates:
            label(name, node, 'DisplayName', item['label'])

    updates = {}
    changes = []
    for name, items in sorted(pending.items()):
        original = documents[name]
        updated = patch_xml(entries[name], list(items.values()))
        parsed = XmlDocument(updated)
        reverse = []
        for patch in items.values():
            path, attr = patch['path'], patch['attribute']
            a, b = original.by_path[path].spans[attr]
            start, end = parsed.by_path[path].spans[attr]
            reverse.append((start, end, entries[name][a:b]))
            changes.append({'member':name, **patch})
        if _apply(updated, reverse) != entries[name]:
            raise EngineError(f'Non-presentation bytes changed in {name}')
        updates[name] = updated
    return updates, {'changes': changes, 'nontranslated_bytes_preserved': True}


def rename_flow_name(data, chart_path, path, expected, new):
    """Rename only a WF flow-node x:Name and its explicitly serialized references."""
    doc = XmlDocument(data)
    graph = read_graph(data, chart_path)
    node = graph.nodes.get(path)
    key = X+'Name'
    if not doc.editable or node is None or node.attributes.get(key) != expected:
        raise EngineError('Flow name precondition failed')
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', new):
        raise EngineError('Expected a simple XAML identifier')
    owner = scope(doc, node, True)
    names = [item for item in doc.nodes if item.path != node.path and item.attributes.get(key) in (expected, new)
             and scope(doc, item, True) == owner]
    if names:
        raise EngineError('Ambiguous or conflicting XAML name')
    if any(d['code'] != 'UNREACHABLE' for d in graph.diagnostics):
        raise EngineError('Cannot rename in an invalid Flowchart')
    edits = [_value(doc, node, new, key)]
    for ref in reference_records('', doc):
        if ref['kind'] != 'xaml' or ref['target'] != expected or ref['scope'] != owner:
            continue
        item = doc.by_path[ref['path']]
        if item.tag == X+'Reference':
            edits.append(_value(doc, item, new, 'Name' if 'Name' in item.spans else None))
        else:
            attr = ref['property']
            value = item.attributes[attr]
            match = MARKUP_REFERENCE.fullmatch(value)
            if not match:
                raise EngineError(f'Unsupported reference format at {item.path}')
            edits.append(_value(doc, item, value[:match.start(2)]+new+value[match.end(2):], attr))
    result = _apply(data, edits)
    after = read_graph(result, chart_path)
    if after.edges != graph.edges or after.diagnostics != graph.diagnostics:
        raise EngineError('XAML rename changed graph topology or diagnostics')
    return result
