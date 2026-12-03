"""Lexical Flowchart edits based on explicit node and connector exemplars."""
import re

from .editing import escape
from .activity_factory import argument_edits, qualify_fragment, requested_identifier, variable_binding_edits
from .errors import EngineError
from .flow_graph import EDGES, read_graph
from .xml_index import SAC, WF, XAML, XmlDocument, local

NAME = '{'+XAML+'}Name'
KEY = '{'+XAML+'}Key'
REFERENCE = '{'+XAML+'}Reference'
GEOMETRY_IDS = {'PointNumber', 'LinkNumber', 'AutoLinkGeometryName', 'ShapeNumber'}
CONNECTORS = {'start': 'ConnectorLocation', 'next': 'ConnectorLocation',
              'true': 'TrueConnector', 'false': 'FalseConnector'}
BAD_GRAPH = {'DUPLICATE_NAME', 'REFERENCE_MISSING', 'CYCLE'}


def _apply(data, edits):
    for start, end, replacement in sorted(edits, reverse=True):
        data = data[:start] + replacement + data[end:]
    return data


def _value(doc, node, value, attribute=None):
    if attribute:
        start, end = node.spans[attribute]
    else:
        start, end = node.start_end, node.text_end
        if node.self_closing or b'<' in doc.buffer[start:end]:
            raise EngineError(f'Expected a lexical text leaf at {node.path}')
    return start, end, escape(value, bool(attribute))


def _render(doc, node, edits):
    return _apply(doc.buffer[node.start:node.end],
                  [(a-node.start, b-node.start, v) for a, b, v in edits])


def _property(doc, node, label):
    candidates = [doc.by_path[p] for p in node.children
                  if EDGES.get(local(doc.by_path[p].tag)) == label
                  and doc.by_path[p].tag.startswith('{'+WF+'}')]
    if len(candidates) != 1 or len(candidates[0].children) != 1:
        raise EngineError(f'Expected one explicit {label} property on {node.path}')
    return candidates[0]


def _visual(doc, node, key):
    values = [doc.by_path[p] for p in node.children
              if local(doc.by_path[p].tag) in ('WorkflowViewStateService.ViewState', 'View')]
    if len(values) == 1:
        matches = [n for n in doc.nodes if n.path.startswith(values[0].path+'/')
                   and n.attributes.get(KEY) == key]
        if len(matches) == 1:
            return matches[0]
    raise EngineError(f'Expected native {key} on {node.path}')


def _pair(value):
    if not re.fullmatch(r'-?\d+(?:\.\d+)?,-?\d+(?:\.\d+)?', value):
        raise EngineError(f'Unsupported view-state coordinates: {value}')
    return tuple(map(float, value.split(',')))


def _point(pair):
    return ','.join(format(value, '.12g') for value in pair)


def _route(start, end):
    bend = (start[0], (start[1]+end[1])/2)
    return ' '.join(map(_point, dict.fromkeys([start, bend, (end[0], bend[1]), end])))


def _allocate(used, value):
    match = re.fullmatch(r'(.*?)([0-9]+)', value)
    if not match:
        raise EngineError(f'Unsupported native identifier: {value}')
    prefix = match[1]
    number = max((int(v[len(prefix):]) for v in used if v.startswith(prefix)
                  and v[len(prefix):].isdigit()), default=-1)+1
    result = prefix+str(number)
    used.add(result)
    return result


def _used(doc):
    groups = {NAME: set(), 'ActivityId': set(), 'geometry': set()}
    for node in doc.nodes:
        for key, value in node.attributes.items():
            if key in groups:
                groups[key].add(value)
            elif key in GEOMETRY_IDS:
                groups['geometry'].add(value)
    return groups


def _membership(doc, chart):
    references = [doc.by_path[p] for p in chart.children if doc.by_path[p].tag == REFERENCE]
    if not references:
        raise EngineError('Flowchart membership needs a native direct x:Reference')
    return references[-1]


def _reference(doc, exemplar, name):
    attribute = 'Name' if 'Name' in exemplar.attributes else None
    return _render(doc, exemplar, [_value(doc, exemplar, name, attribute)])


def _wrap(doc, prop, payload):
    child = doc.by_path[prop.children[0]]
    return _render(doc, prop, [(child.start, child.end, payload)])


def _compatible(source, destination):
    if any(destination.namespaces.get(prefix) != value
           for prefix, value in source.namespaces.items()):
        raise EngineError(f'Incompatible namespace bindings at {source.path}')


def _selected(data, chart_path, source_path, label):
    doc = XmlDocument(data)
    if not doc.editable:
        raise EngineError('Flowchart edits require UTF-8')
    graph = read_graph(data, chart_path)
    if BAD_GRAPH.intersection(d['code'] for d in graph.diagnostics):
        raise EngineError('Flowchart contains duplicate names, missing references or cycles')
    matches = [e for e in graph.edges if e.source == source_path and e.label == label]
    if len(matches) != 1:
        raise EngineError(f'Expected one {label} edge at {source_path}')
    source = doc.by_path[source_path]
    prop = _property(doc, source, label)
    return doc, doc.by_path[chart_path], source, prop


def _splice(doc, chart, source, prop, label, fragment, names, first_entry, *, extra_edits=()):
    old = doc.by_path[prop.children[0]]
    registration = _membership(doc, chart)
    connector = _visual(doc, source, CONNECTORS[label])
    points = connector.text.split()
    if len(points) < 2:
        raise EngineError(f'Expected native connector route at {connector.path}')
    edits = [(old.start, old.end, fragment),
             _value(doc, connector, _route(_pair(points[0]), first_entry)),
             (registration.end, registration.end,
              b''.join(b'\n'+_reference(doc, registration, n) for n in names))]
    result = _apply(doc.buffer, [*edits, *extra_edits])
    graph = read_graph(result, chart.path)
    if BAD_GRAPH.intersection(d['code'] for d in graph.diagnostics):
        raise EngineError(f'Flowchart edit failed graph verification: {graph.diagnostics}')
    return result


def _step(doc, step, next_exemplar, payload, used, position, target, properties=None,
          activity_exemplar=None, arguments=None, identifiers=None, group=None):
    if step.tag != '{'+WF+'}FlowStep' or NAME not in step.attributes:
        raise EngineError('Expected a named native FlowStep')
    name = _allocate(used[NAME], step.attributes[NAME])
    loc = _visual(doc, step, 'ShapeLocation')
    size = _pair(_visual(doc, step, 'ShapeSize').text)
    connector = _visual(doc, step, 'ConnectorLocation')
    edits = [_value(doc, step, name, NAME), _value(doc, loc, _point(position)),
             _value(doc, connector, _route((position[0]+size[0]/2, position[1]+size[1]), target))]
    action = None
    next_prop = None
    for path in step.children:
        node = doc.by_path[path]
        if node.tag == '{'+WF+'}FlowStep.Next':
            next_prop = _property(doc, step, 'next')
        elif local(node.tag) not in ('WorkflowViewStateService.ViewState', 'View'):
            if action is not None:
                raise EngineError(f'Expected one activity at {step.path}')
            action = node
    if action is None:
        raise EngineError(f'Missing activity at {step.path}')
    if group is None:
        action_doc, action_node = activity_exemplar or (doc, action)
        rendered = _render_action(action_doc, action_node, action, used, properties, arguments, identifiers,
                                  native_override=activity_exemplar is not None)
    else:
        seq_doc, exemplar, items, title = group
        activities = [_render_action(*item['activity_exemplar'], exemplar, used,
                                     item.get('properties'), item.get('arguments'),
                                     item.get('identifiers'), native_override=True)
                      for item in items]
        rendered = _sequence_shell(seq_doc, exemplar, action, activities, title)
    edits.append((action.start, action.end, rendered))
    if next_prop is None:
        edits.append((step.text_end, step.text_end,
                      _wrap(*next_exemplar, payload)))
    else:
        child = doc.by_path[next_prop.children[0]]
        edits.append((child.start, child.end, payload))
    return _render(doc, step, edits), name, (position[0]+size[0]/2, position[1])


def _render_action(action_doc, action_node, context, used, properties=None, arguments=None, identifiers=None,
                   *, native_override=False, preserved_id=None):
    if native_override and (not action_node.tag.startswith('{'+SAC+'}') or '.' in local(action_node.tag)):
        raise EngineError('Expected a native SAC activity')
    for child in action_doc.nodes:
        if child.path.startswith(action_node.path+'/') and (NAME in child.attributes or
                'ActivityId' in child.attributes or child.tag == REFERENCE):
            raise EngineError(f'Nested identifiers require subgraph cloning at {child.path}')
    if action_node.tag == '{'+WF+'}Flowchart':
        raise EngineError('Nested Flowcharts require a subgraph operation')
    changes = {}
    identifiers = identifiers or {}
    if set(identifiers)-GEOMETRY_IDS:
        raise EngineError('Unsupported explicit activity identifier')
    for key, value in action_node.attributes.items():
        if key in GEOMETRY_IDS and value and not value.startswith('{'):
            if key in identifiers:
                changes[key] = requested_identifier(key, value, identifiers[key], used['geometry'])
                used['geometry'].add(changes[key])
            else:
                changes[key] = _allocate(used['geometry'], value)
        elif key == 'ActivityId':
            changes[key] = preserved_id if preserved_id is not None else _allocate(used['ActivityId'], value)
        elif key == NAME:
            raise EngineError(f'Named activity requires subgraph cloning at {action_node.path}')
    if set(identifiers)-changes.keys():
        raise EngineError('Requested identifier lacks a native property')
    for key, value in (properties or {}).items():
        if (key in changes or key in GEOMETRY_IDS or key not in action_node.spans
                or key in ('Positioning', 'CreationType', 'VariableType')):
            raise EngineError(f'Cannot replace activity property {key}')
        changes[key] = value
    action_edits = [_value(action_doc, action_node, value, key) for key, value in changes.items()]
    action_edits.extend(argument_edits(action_doc, action_node, arguments or {}))
    action_edits.extend(variable_binding_edits(action_doc, action_node, properties or {}))
    rendered = _render(action_doc, action_node, action_edits)
    if native_override and any(context.namespaces.get(key) != value
                               for key, value in action_node.namespaces.items()):
        # Keep the original template prefix bindings local to the cloned activity.
        opener = action_node.start_end - action_node.start
        opener += sum(len(value) - (end-start) for start, end, value in action_edits
                      if end <= action_node.start_end)
        lexical = XmlDocument(qualify_fragment(rendered, opener, action_node.namespaces))
        rendered = lexical.buffer
    return rendered


def _sequence_shell(doc, native, context, fragments, title=None):
    if native.tag != '{'+WF+'}Sequence' or native.self_closing or NAME in native.attributes:
        raise EngineError('Expected an explicit native Sequence shell without x:Name')
    _compatible(native, context)
    observed = [doc.by_path[p] for p in native.children
                if not local(doc.by_path[p].tag).startswith('WorkflowViewStateService.')]
    if not observed or any('.' in local(child.tag) for child in observed):
        raise EngineError('Sequence shell must demonstrate directly serialized activities')
    edits = [(child.start, child.end, b'') for child in observed]
    edits.append((native.text_end, native.text_end, b''.join(fragments)))
    if title is not None:
        if 'DisplayName' not in native.spans:
            raise EngineError('Sequence shell must expose a native DisplayName')
        edits.append(_value(doc, native, title, 'DisplayName'))
    return _render(doc, native, edits)


def _by_activity_id(doc, identifier):
    matches = [n for n in doc.nodes if n.tag.startswith('{'+SAC+'}')
               and n.attributes.get('ActivityId') == identifier]
    if not doc.editable or len(matches) != 1:
        raise EngineError(f'Expected unique ActivityId {identifier} in UTF-8 SAC XAML')
    return matches[0]


def remove_sequence_activity(data, identifier):
    doc = XmlDocument(data)
    node = _by_activity_id(doc, identifier)
    if doc.by_path[node.parent].tag != '{'+WF+'}Sequence':
        raise EngineError('Removal requires a direct Sequence activity')
    return _apply(data, [(node.start, node.end, b'')])


def replace_native_activity(data, identifier, action):
    doc = XmlDocument(data)
    old = _by_activity_id(doc, identifier)
    new_doc, new_node = action['activity_exemplar']
    if old.tag != new_node.tag or 'ActivityId' not in new_node.spans:
        raise EngineError('Replacement must keep the native activity class and ActivityId property')
    original_without = XmlDocument(_apply(data, [(old.start, old.end, b'')]))
    replacement = _render_action(new_doc, new_node, old, _used(original_without),
                                 action.get('properties'), action.get('arguments'), action.get('identifiers'),
                                 native_override=True, preserved_id=identifier)
    return _apply(data, [(old.start, old.end, replacement)])


def move_sequence_activity(data, identifier, after, seq_doc, native, title, *, retarget_mark=False):
    doc = XmlDocument(data)
    source, target = _by_activity_id(doc, identifier), _by_activity_id(doc, after)
    if source.path == target.path or doc.by_path[source.parent].tag != '{'+WF+'}Sequence':
        raise EngineError('Move requires an activity in a Sequence and a distinct target')
    target_parent = doc.by_path[target.parent]
    if target_parent.tag not in ('{'+WF+'}FlowStep', '{'+WF+'}Sequence'):
        raise EngineError('Move target must be a direct activity of a FlowStep or Sequence')
    _compatible(source, target)
    moved = data[source.start:source.end]
    if retarget_mark:
        point = target.attributes.get('PointNumber', '')
        if (source.tag != '{'+SAC+'}SetMarkPointActivity' or 'PointNumber' not in source.spans
                or not re.fullmatch(r'A?P[0-9]+', point)):
            raise EngineError('Mark retargeting requires a native mark and literal destination point')
        moved = _render(doc, source, [_value(doc, source, point, 'PointNumber')])
    if target_parent.tag == '{'+WF+'}Sequence':
        return _apply(data, [(source.start, source.end, b''), (target.end, target.end, moved)])
    wrapped = _sequence_shell(seq_doc, native, target, [data[target.start:target.end], moved], title)
    return _apply(data, [(source.start, source.end, b''), (target.start, target.end, wrapped)])


def insert_flow_step(data, chart_path, source_path, label, template_data,
                     template_chart, template_path, *, properties=None, activity_exemplar=None,
                     arguments=None, identifiers=None):
    """Split an inline or reference edge with a native activity and FlowStep."""
    doc, chart, source, prop = _selected(data, chart_path, source_path, label)
    native = XmlDocument(template_data)
    step = read_graph(template_data, template_chart).nodes.get(template_path)
    if not native.editable or step is None:
        raise EngineError('Expected a UTF-8 FlowStep exemplar in the selected chart')
    _compatible(step, prop)
    connector = _visual(doc, source, CONNECTORS[label])
    target = _pair(connector.text.split()[-1])
    positions = [_pair(n.text)[0] for n in doc.nodes if n.attributes.get(KEY) == 'ShapeLocation']
    position = (max(positions, default=target[0])+240, target[1])
    old = doc.by_path[prop.children[0]]
    next_exemplar = (doc, prop) if prop.tag == '{'+WF+'}FlowStep.Next' else (
        native, _property(native, step, 'next'))
    if activity_exemplar:
        action_data, action_path = activity_exemplar
        action_doc = XmlDocument(action_data)
        if not action_doc.editable or action_path not in action_doc.by_path:
            raise EngineError('Expected a UTF-8 activity exemplar at the selected path')
        activity_exemplar = (action_doc, action_doc.by_path[action_path])
    fragment, name, entry = _step(native, step, next_exemplar,
                                 doc.buffer[old.start:old.end], _used(doc),
                                 position, target, properties, activity_exemplar, arguments, identifiers)
    return _splice(doc, chart, source, prop, label, fragment, [name], entry)


def _decision(doc, node, used, condition, position, arms, labels=None):
    if node.tag != '{'+WF+'}FlowDecision' or NAME not in node.attributes or 'Condition' not in node.spans:
        raise EngineError('Expected a named FlowDecision with native Condition attribute')
    name = _allocate(used[NAME], node.attributes[NAME])
    loc = _visual(doc, node, 'ShapeLocation')
    width, height = _pair(_visual(doc, node, 'ShapeSize').text)
    x, y = position
    edits = [_value(doc, node, name, NAME), _value(doc, node, condition, 'Condition'),
             _value(doc, loc, _point(position))]
    for key, value in (labels or {}).items():
        if key == 'display_name':
            if 'DisplayName' not in node.spans:
                raise EngineError('Expected an observed FlowDecision DisplayName')
            edits.append(_value(doc, node, value, 'DisplayName'))
        else:
            slot = _visual(doc, node, {'true_label':'TrueLabel','false_label':'FalseLabel'}[key])
            edits.append(_value(doc, slot, value))
    for label, dx, (payload, entry) in zip(('true', 'false'), (0, width), arms):
        prop = _property(doc, node, label)
        child = doc.by_path[prop.children[0]]
        connector = _visual(doc, node, CONNECTORS[label])
        edits.extend([(child.start, child.end, payload),
                      _value(doc, connector, _route((x+dx, y+height/2), entry))])
    return _render(doc, node, edits), name, (x+width/2, y)


def _decision_context(data, chart_path, source_path, label, template_data, template_chart,
                      decision_path, step_paths):
    doc, chart, source, prop = _selected(data, chart_path, source_path, label)
    native = XmlDocument(template_data)
    nodes = read_graph(template_data, template_chart).nodes
    if not native.editable or any(path not in nodes for path in (decision_path, *step_paths)):
        raise EngineError('Expected native decision and branch FlowSteps in the selected chart')
    decision = nodes[decision_path]
    steps = [nodes[path] for path in step_paths]
    for node in (decision, *steps):
        _compatible(node, prop)
    old = doc.by_path[prop.children[0]]
    join_name = old.attributes.get('Name', old.text.strip()) if old.tag == REFERENCE else old.attributes.get(NAME)
    if not join_name:
        raise EngineError(f'Convergence requires x:Name on {old.path}')
    target = _pair(_visual(doc, source, CONNECTORS[label]).text.split()[-1])
    positions = [_pair(n.text)[0] for n in doc.nodes if n.attributes.get(KEY) == 'ShapeLocation']
    x = max(positions, default=target[0])+240
    registration = _membership(doc, chart)
    join = _reference(doc, registration, join_name)
    return doc, chart, source, prop, native, decision, steps, old, join, target, x


def insert_flow_decision(data, chart_path, source_path, label, template_data,
                         template_chart, decision_path, condition, true_step_path,
                         false_step_path, *, true_properties=None, false_properties=None,
                         true_action=None, false_action=None):
    """Insert two native branch steps converging on the original edge target."""
    doc, chart, source, prop, native, decision, steps, old, join, target, x = _decision_context(
        data, chart_path, source_path, label, template_data, template_chart,
        decision_path, (true_step_path, false_step_path))
    used = _used(doc)
    arms = []
    names = []
    payloads = (doc.buffer[old.start:old.end], join)
    for index, (step, payload, properties, action) in enumerate(zip(
            steps, payloads, (true_properties, false_properties), (true_action, false_action))):
        next_exemplar = (native, _property(native, step, 'next'))
        fragment, name, entry = _step(native, step, next_exemplar, payload, used,
                                     (x+index*280, target[1]+120), target,
                                     **(action or {'properties': properties}))
        arms.append((fragment, entry))
        names.append(name)
    fragment, name, entry = _decision(native, decision, used, condition,
                                      (x+230, target[1]), arms)
    return _splice(doc, chart, source, prop, label, fragment, [name, *names], entry)


def clone_subgraph(data, chart_path, source_path, label, template_data,
                   template_chart, entry_path, exit_path):
    """Clone an inline, single-entry region with all its exits at one join.

    Geometry and VB identifier remapping covers the statically recognized
    serialization. External symbol references retain their original values.
    """
    from collections import defaultdict
    from .inventory import reference_records

    doc, chart, source, prop = _selected(data, chart_path, source_path, label)
    native = XmlDocument(template_data)
    graph = read_graph(template_data, template_chart)
    if not native.editable or BAD_GRAPH.intersection(d['code'] for d in graph.diagnostics):
        raise EngineError('Expected an unambiguous acyclic UTF-8 template')
    if entry_path not in graph.nodes or exit_path not in graph.nodes or entry_path == exit_path:
        raise EngineError('Expected distinct region entry and exit flow nodes')
    entry = graph.nodes[entry_path]
    _compatible(entry, prop)
    outgoing = defaultdict(list)
    for edge in graph.edges:
        outgoing[edge.source].append(edge)
    region = set()
    pending = [entry_path]
    exits = []
    while pending:
        path = pending.pop()
        if path in region:
            continue
        if not (path == entry_path or path.startswith(entry_path+'/')) or not outgoing[path]:
            raise EngineError(f'Region must be inline and converge at the selected exit: {path}')
        region.add(path)
        for edge in outgoing[path]:
            if edge.target == exit_path:
                exits.append((edge, _property(native, graph.nodes[path], edge.label)))
            else:
                pending.append(edge.target)
    if not exits:
        raise EngineError('Region has no connection to the selected exit')
    exits.sort(key=lambda item: item[1].start)
    exit_children = [native.by_path[p.children[0]] for _, p in exits]
    excluded = tuple(n.path+'/' for n in exit_children)
    excluded_roots = {n.path for n in exit_children}
    elements = [n for n in native.nodes if (n.path == entry_path or n.path.startswith(entry_path+'/'))
                and n.path not in excluded_roots and not n.path.startswith(excluded)]
    if any(n.tag == '{'+WF+'}Flowchart' or
           (local(n.tag) in ('FlowStep', 'FlowDecision', 'FlowSwitch') and n.path not in region)
           for n in elements):
        raise EngineError('Region has additional flow nodes or nested Flowcharts')
    used = _used(doc)
    variable_used = {v.casefold() for node in doc.nodes for v in
                     (node.attributes.get('VariableName', ''), node.attributes.get('Name', ''))}
    names = {}
    symbols = {}
    attributes = {}
    for node in elements:
        for key, value in node.attributes.items():
            if key in (NAME, 'ActivityId'):
                new = _allocate(used[key], value)
                if key == NAME:
                    if value in names:
                        raise EngineError(f'Ambiguous region x:Name {value}')
                    names[value] = new
            elif key in GEOMETRY_IDS and value and not value.startswith(('{', '[')):
                new = _allocate(used['geometry'], value)
            elif node.tag == '{'+SAC+'}InternalVariableDefine' and key == 'VariableName':
                new = _allocate(variable_used, value.casefold()+'_clone1')
            else:
                continue
            if key in GEOMETRY_IDS or key == 'VariableName':
                if value.casefold() in symbols:
                    raise EngineError(f'Ambiguous region definition {value}')
                symbols[value.casefold()] = new
            attributes[node.path, key] = new

    old = doc.by_path[prop.children[0]]
    old_name = old.attributes.get('Name', old.text.strip()) if old.tag == REFERENCE else old.attributes.get(NAME)
    if not old_name and len(exits) > 1:
        raise EngineError('Multiple exits require a named destination node')
    destination_endpoint = _pair(_visual(doc, source, CONNECTORS[label]).text.split()[-1])
    registration = _membership(doc, chart)
    edits = []
    for i, ((edge, _), child) in enumerate(zip(exits, exit_children)):
        replacement = doc.buffer[old.start:old.end] if i == 0 else _reference(doc, registration, old_name)
        edits.append((child.start, child.end, replacement))

    locations = [_pair(n.text)[0] for n in doc.nodes if n.attributes.get(KEY) == 'ShapeLocation']
    entry_location = _pair(_visual(native, entry, 'ShapeLocation').text)
    width = _pair(_visual(native, entry, 'ShapeSize').text)[0]
    min_x = min(_pair(_visual(native, graph.nodes[p], 'ShapeLocation').text)[0] for p in region)
    dx = max(locations, default=0)+240-min_x
    exit_routes = {_visual(native, graph.nodes[e.source], CONNECTORS[e.label]).path for e, _ in exits}
    refs = defaultdict(list)
    for ref in reference_records('', native):
        refs[ref['path']].append(ref)
    tokens = re.compile(r'"(?:[^"]|"")*"|(?<![.\w])\b[A-Za-z_]\w*\b')

    def expression(value):
        return tokens.sub(lambda match: symbols.get(match[0].casefold(), match[0]), value)

    for node in elements:
        for key, value in node.attributes.items():
            new = attributes.get((node.path, key), value)
            for ref in refs[node.path]:
                if node.tag == REFERENCE and key == 'Name' and value in names:
                    new = names[value]
                elif ref['property'] == key and ref['kind'] == 'xaml' and ref['target'] in names:
                    new = re.sub(r'(?<!\w)'+re.escape(ref['target'])+r'(?=\s*\})',
                                 names[ref['target']], new)
            if key in ('FromPoint', 'StartPoint', 'EndPoint', 'VariableName', 'OldVariableName'):
                new = symbols.get(value.casefold(), new)
            elif key == 'Links':
                new = expression(value)
            elif value.strip().startswith('['):
                new = expression(value)
            if new != value:
                edits.append(_value(native, node, new, key))
        key = node.attributes.get(KEY)
        value = node.text
        if key == 'ShapeLocation' or key in CONNECTORS.values():
            points = [(x+dx, y) for x, y in map(_pair, value.split())]
            new = _route(points[0], destination_endpoint) if node.path in exit_routes else ' '.join(map(_point, points))
        elif node.tag == REFERENCE and value.strip() in names:
            new = names[value.strip()]
        elif value.strip().startswith('[') or any(r['kind'] == 'link' and r['property'] == '#text' for r in refs[node.path]):
            new = expression(value)
        else:
            continue
        if new != value:
            edits.append(_value(native, node, new))
    region_names = [names[n.attributes[NAME]] for n in elements if n.path in region and NAME in n.attributes]
    if len(region_names) != len(region):
        raise EngineError('All cloned flow nodes must have native x:Name attributes')
    fragment = _render(native, entry, edits)
    return _splice(doc, chart, source, prop, label, fragment, region_names,
                   (entry_location[0]+dx+width/2, entry_location[1]))


def insert_progressive_decisions(data, chart_path, source_path, label, template_data,
                                 template_chart, decision_path, step_path, queries, *,
                                 fallback_properties=None, actions=None, fallback_action=None,
                                 preparations=None, fallback_target=None, decision_labels=None, guards=None, success_via=None):
    """Try queries in order. First True and the final False converge at the old target.

    Each query is a pair of a native Condition expression and activity overrides.
    """
    queries = tuple(queries)
    if not queries:
        raise EngineError('At least one progressive query is required')
    if actions is None:
        actions = [{'properties': properties} for _, properties in queries]
    if preparations is None:
        preparations = [()] * len(queries)
    if len(actions) != len(queries) or len(preparations) != len(queries):
        raise EngineError('A first-valid action and preparation list are required per query')
    doc, chart, source, prop, native, decision, (step,), old, join, target, x = _decision_context(
        data, chart_path, source_path, label, template_data, template_chart, decision_path, (step_path,))
    next_exemplar = (native, _property(native, step, 'next'))
    used = _used(doc)
    y = target[1]
    fallback = join
    fallback_point = target
    if fallback_target is not None:
        nodes = [n for n in read_graph(data, chart_path).nodes.values() if n.attributes.get(NAME) == fallback_target]
        if len(nodes) != 1:
            raise EngineError('Fallback must name a unique existing Flowchart node')
        fallback = _reference(doc, _membership(doc, chart), fallback_target)
        left, top = _pair(_visual(doc, nodes[0], 'ShapeLocation').text)
        width, _ = _pair(_visual(doc, nodes[0], 'ShapeSize').text)
        fallback_point = left+width/2, top
    success_payload = doc.buffer[old.start:old.end]
    success_point = target
    success_reference = join
    extra_edits = ()
    if success_via is not None:
        if fallback_target is not None or old.tag == REFERENCE:
            raise EngineError('success_via requires the original shared continuation inline and an unchanged fallback')
        graph = read_graph(data, chart_path)
        via = next((node for node in graph.nodes.values() if node.attributes.get(NAME) == success_via), None)
        if via is None or via.tag != '{'+WF+'}FlowStep' or via.start <= old.end:
            raise EngineError('success_via requires a later, disjoint native FlowStep')
        incoming = [edge for edge in graph.edges if edge.target == via.path and edge.reference_path is None]
        onward = [edge for edge in graph.edges if edge.source == via.path]
        if len(incoming) != 1 or len(onward) != 1 or onward[0].target != old.path or not onward[0].reference_path:
            raise EngineError('success_via must be inline and already lead to the shared continuation by reference')
        _compatible(via, prop)
        _compatible(old, doc.by_path[via.path])
        ref = doc.by_path[onward[0].reference_path]
        if ref.tag != REFERENCE:
            raise EngineError('success_via requires a native Next reference element')
        # Move the continuation inside the reused step. Existing later routes
        # now point backward to that step, as in the original serialization.
        success_payload = _render(doc, via, [(ref.start, ref.end, success_payload)])
        success_reference = _reference(doc, _membership(doc, chart), success_via)
        extra_edits = ((via.start, via.end, success_reference),)
        left, top = _pair(_visual(doc, via, 'ShapeLocation').text)
        width, _ = _pair(_visual(doc, via, 'ShapeSize').text)
        success_point = left+width/2, top
    fragment, name, entry = _step(native, step, next_exemplar, fallback, used,
                                  (x+310, y+140*len(queries)), fallback_point,
                                  **(fallback_action or {'properties': fallback_properties}))
    false_arm = (fragment, entry)
    false_name = name
    names = [name]
    for i in reversed(range(len(queries))):
        condition, _ = queries[i]
        payload = success_reference if i else success_payload
        action, action_name, action_entry = _step(native, step, next_exemplar, payload, used,
                                                   (x, y+140*i+100), success_point, **actions[i])
        fragment, name, entry = _decision(native, decision, used, condition,
                                          (x+340, y+140*i), ((action, action_entry), false_arm),
                                          labels=decision_labels[i] if decision_labels else None)
        names.extend((name, action_name))
        if guards and guards[i] is not None:
            guard, work, labels = guards[i]
            work_fragment, work_name, work_entry = _step(
                native, step, next_exemplar, fragment, used,
                (x+340, y+140*i-40), entry, **work)
            skip = _reference(doc, _membership(doc, chart), false_name), false_arm[1]
            fragment, name, entry = _decision(native, decision, used, guard,
                (x+340, y+140*i-80), ((work_fragment, work_entry), skip), labels)
            names.extend((work_name, name))
        for j, prepare in reversed(tuple(enumerate(preparations[i]))):
            fragment, name, entry = _step(native, step, next_exemplar, fragment, used,
                                          (x+340, y+140*i-40*(len(preparations[i])-j)), entry,
                                          **prepare)
            names.append(name)
        false_arm = (fragment, entry)
        false_name = name
    return _splice(doc, chart, source, prop, label, fragment, names, entry, extra_edits=extra_edits)
