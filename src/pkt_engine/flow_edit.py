"""Lexical Flowchart edits based on explicit node and connector exemplars."""
import re

from .editing import escape
from .activity_factory import argument_edits, requested_identifier, variable_binding_edits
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


def _splice(doc, chart, source, prop, label, fragment, names, first_entry):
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
    result = _apply(doc.buffer, edits)
    graph = read_graph(result, chart.path)
    if BAD_GRAPH.intersection(d['code'] for d in graph.diagnostics):
        raise EngineError(f'Flowchart edit failed graph verification: {graph.diagnostics}')
    return result


def _step(doc, step, next_exemplar, payload, used, position, target, properties=None,
          activity_exemplar=None, arguments=None, identifiers=None):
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
    action_doc, action_node = activity_exemplar or (doc, action)
    if activity_exemplar:
        if not action_node.tag.startswith('{'+SAC+'}') or '.' in local(action_node.tag):
            raise EngineError('Expected a native SAC activity')
        _compatible(action_node, action)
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
            changes[key] = _allocate(used['ActivityId'], value)
        elif key == NAME:
            raise EngineError(f'Named activity requires subgraph cloning at {action.path}')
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
    edits.append((action.start, action.end, _render(action_doc, action_node, action_edits)))
    if next_prop is None:
        edits.append((step.text_end, step.text_end,
                      _wrap(*next_exemplar, payload)))
    else:
        child = doc.by_path[next_prop.children[0]]
        edits.append((child.start, child.end, payload))
    return _render(doc, step, edits), name, (position[0]+size[0]/2, position[1])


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


def _decision(doc, node, used, condition, position, arms):
    if node.tag != '{'+WF+'}FlowDecision' or NAME not in node.attributes or 'Condition' not in node.spans:
        raise EngineError('Expected a named FlowDecision with native Condition attribute')
    name = _allocate(used[NAME], node.attributes[NAME])
    loc = _visual(doc, node, 'ShapeLocation')
    width, height = _pair(_visual(doc, node, 'ShapeSize').text)
    x, y = position
    edits = [_value(doc, node, name, NAME), _value(doc, node, condition, 'Condition'),
             _value(doc, loc, _point(position))]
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
                                 preparations=None):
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
    fragment, name, entry = _step(native, step, next_exemplar, join, used,
                                  (x+310, y+140*len(queries)), target,
                                  **(fallback_action or {'properties': fallback_properties}))
    false_arm = (fragment, entry)
    names = [name]
    for i in reversed(range(len(queries))):
        condition, _ = queries[i]
        payload = join if i else doc.buffer[old.start:old.end]
        action, action_name, action_entry = _step(native, step, next_exemplar, payload, used,
                                                   (x, y+140*i+100), target, **actions[i])
        fragment, name, entry = _decision(native, decision, used, condition,
                                          (x+340, y+140*i), ((action, action_entry), false_arm))
        names.extend((name, action_name))
        for j, prepare in reversed(tuple(enumerate(preparations[i]))):
            fragment, name, entry = _step(native, step, next_exemplar, fragment, used,
                                          (x+340, y+140*i-40*(len(preparations[i])-j)), entry,
                                          **prepare)
            names.append(name)
        false_arm = (fragment, entry)
    return _splice(doc, chart, source, prop, label, fragment, names, entry)
