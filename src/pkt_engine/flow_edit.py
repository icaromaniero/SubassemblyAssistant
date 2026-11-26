"""Lexical Flowchart edits based on explicit node and connector exemplars."""
import re

from .editing import escape
from .errors import EngineError
from .flow_graph import EDGES, read_graph
from .xml_index import WF, XAML, XmlDocument, local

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
    return _render(doc, exemplar, [_value(doc, exemplar, name)])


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


def _step(doc, step, next_exemplar, payload, used, position, target, properties=None):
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
    if doc.buffer[action.start:action.end].find(b'<', 1) != -1:
        for child in doc.nodes:
            if child.path.startswith(action.path+'/') and (NAME in child.attributes or
                    'ActivityId' in child.attributes or child.tag == REFERENCE):
                raise EngineError(f'Nested identifiers require subgraph cloning at {child.path}')
    changes = {}
    for key, value in action.attributes.items():
        if key in GEOMETRY_IDS and value and not value.startswith('{'):
            changes[key] = _allocate(used['geometry'], value)
        elif key == 'ActivityId':
            changes[key] = _allocate(used['ActivityId'], value)
        elif key == NAME:
            raise EngineError(f'Named activity requires subgraph cloning at {action.path}')
    for key, value in (properties or {}).items():
        if key in changes or key in GEOMETRY_IDS or key not in action.spans or key == 'Positioning':
            raise EngineError(f'Cannot replace activity property {key}')
        changes[key] = value
    edits.extend(_value(doc, action, value, key) for key, value in changes.items())
    if next_prop is None:
        edits.append((step.text_end, step.text_end,
                      _wrap(*next_exemplar, payload)))
    else:
        child = doc.by_path[next_prop.children[0]]
        edits.append((child.start, child.end, payload))
    return _render(doc, step, edits), name, (position[0]+size[0]/2, position[1])


def insert_flow_step(data, chart_path, source_path, label, template_data,
                     template_chart, template_path, *, properties=None):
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
    next_exemplar = (doc, prop) if label == 'next' else (
        native, _property(native, step, 'next'))
    fragment, name, entry = _step(native, step, next_exemplar,
                                 doc.buffer[old.start:old.end], _used(doc),
                                 position, target, properties)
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
    join_name = old.text.strip() if old.tag == REFERENCE else old.attributes.get(NAME)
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
                         false_step_path, *, true_properties=None, false_properties=None):
    """Insert two native branch steps converging on the original edge target."""
    doc, chart, source, prop, native, decision, steps, old, join, target, x = _decision_context(
        data, chart_path, source_path, label, template_data, template_chart,
        decision_path, (true_step_path, false_step_path))
    used = _used(doc)
    arms = []
    names = []
    payloads = (doc.buffer[old.start:old.end], join)
    for index, (step, payload, properties) in enumerate(zip(
            steps, payloads, (true_properties, false_properties))):
        next_exemplar = (native, _property(native, step, 'next'))
        fragment, name, entry = _step(native, step, next_exemplar, payload, used,
                                     (x+index*280, target[1]+120), target, properties)
        arms.append((fragment, entry))
        names.append(name)
    fragment, name, entry = _decision(native, decision, used, condition,
                                      (x+230, target[1]), arms)
    return _splice(doc, chart, source, prop, label, fragment, [name, *names], entry)
