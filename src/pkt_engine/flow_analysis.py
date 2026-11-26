"""Forward must-definition analysis of supported, explicit Flowchart paths."""
from collections import defaultdict
from graphlib import TopologicalSorter, CycleError
import re

from .errors import EngineError
from .flow_graph import read_graph
from .inventory import LINK_TYPES, POINT_TYPES, reference_records
from .xml_index import SAC, WF, XAML, XmlDocument, local

_IDENTIFIER = re.compile(r'\b[A-Za-z_]\w*\b')
_STRING = re.compile(r'"(?:[^"]|"")*"')


def _symbol(kind, value):
    return kind, value.casefold()


def _definitions(node):
    if not node.tag.startswith('{'+SAC+'}'):
        return set()
    kind = local(node.tag)
    properties = []
    if kind in POINT_TYPES:
        properties.append(('point', 'PointNumber'))
    if kind in LINK_TYPES:
        properties.append(('link', 'LinkNumber'))
    if node.attributes.get('AutoLink', '').casefold() == 'true':
        properties.append(('link', 'AutoLinkGeometryName'))
    if kind == 'InternalVariableDefine':
        properties.append(('variable', 'VariableName'))
    return {_symbol(symbol_kind, node.attributes[prop]) for symbol_kind, prop in properties
            if node.attributes.get(prop) and not node.attributes[prop].startswith(('{', '['))}


def analyze_availability(data, chart_path, definitions, uses, *, initial=(), known=()):
    """Check typed use sets against definitions on every structurally reachable path.

    The caller supplies transfers for opaque activities. Presence along every
    serialized path is a static fact and does not establish target or geometry validity.
    """
    graph = read_graph(data, chart_path)
    if any(d['code'] in ('DUPLICATE_NAME', 'REFERENCE_MISSING') for d in graph.diagnostics):
        raise EngineError('Availability requires unambiguous flow references')
    predecessors = defaultdict(set)
    for edge in graph.edges:
        predecessors[edge.target].add(edge.source)
    if set(definitions).union(uses).difference(graph.nodes):
        raise EngineError('Availability facts must reference nodes in the selected chart')
    declared = set(initial) | set(known)
    for values in definitions.values():
        declared.update(values)
    after = {chart_path: set(initial)}
    diagnostics = []
    try:
        for path in TopologicalSorter(predecessors).static_order():
            if path == chart_path:
                continue
            reachable = [after[p] for p in predecessors[path] if p in after]
            if not reachable:
                continue
            before = set.intersection(*reachable)
            for kind, target in sorted(set(uses.get(path, ())) - before):
                code = 'AVAILABILITY_UNPROVEN' if (kind, target) in declared else 'REFERENCE_MISSING'
                diagnostics.append(dict(code=code, path=path, kind=kind, target=target))
            after[path] = before | set(definitions.get(path, ()))
    except CycleError as exc:
        raise EngineError('Availability requires an acyclic flowchart') from exc
    return diagnostics


def analyze_native_availability(data, chart_path):
    """Infer literal geometry and known VB symbol uses for simple SAC steps.

    Direct Sequence activities transfer in order. Other nested workflows are opaque.
    Arbitrary VB names, methods and computed IDs are outside coverage.
    """
    doc = XmlDocument(data)
    graph = read_graph(data, chart_path)
    chart = doc.by_path[chart_path]
    known = set().union(*(_definitions(node) for node in doc.nodes))
    initial = set()
    for node in doc.nodes:
        name = node.attributes.get('Name')
        if not name:
            continue
        if node.tag == '{'+XAML+'}Property' and node.attributes.get('Type', '').startswith(('InArgument(', 'InOutArgument(')):
            initial.add(_symbol('variable', name))
        if node.tag == '{'+WF+'}Variable' and node.parent in chart.children:
            initial.add(_symbol('variable', name))
    by_name = defaultdict(set)
    for kind, name in known | initial:
        by_name[name].add(kind)

    records = defaultdict(set)
    for ref in reference_records('', doc):
        if ref['kind'] != 'xaml':
            records[ref['path']].add(_symbol(ref['kind'], ref['target']))
    for node in doc.nodes:
        if node.tag == '{'+SAC+'}SetMarkPointActivity':
            target = node.attributes.get('PointNumber', '')
            if re.fullmatch(r'A?P\d+', target, re.I):
                records[node.path].add(_symbol('point', target))
        key = node.attributes.get('{'+XAML+'}Key', '')
        kind = {'IntersectionLinkPointSlope_FirstLink': 'link',
                'IntersectionLinkPointSlope_Point': 'point'}.get(key)
        if (kind and node.tag == '{'+WF+'}InArgument'
                and node.attributes.get('{'+XAML+'}TypeArguments') == 'x:String'
                and re.fullmatch(r'A?[PL]\d+', node.text.strip(), re.I)):
            records[node.path].add(_symbol(kind, node.text.strip()))
    definitions = {}
    uses = defaultdict(set)
    indexed_children = defaultdict(list)
    for node in doc.nodes:
        indexed_children[node.parent].append(node)

    def collect_expression(value, path):
        expression = _STRING.sub('', value)
        for match in _IDENTIFIER.finditer(expression):
            if expression[:match.start()].rstrip().endswith('.'):
                continue
            token = match[0].casefold()
            kinds = by_name.get(token, ())
            if not kinds and re.fullmatch(r'a?p\d+', token):
                kinds = ('point',)
            if not kinds and re.fullmatch(r'a?l\d+', token):
                kinds = ('link',)
            uses[path].update((kind, token) for kind in kinds)

    def collect(node, path):
        uses[path].update(records[node.path])
        for value in (*node.attributes.values(), node.text):
            if value.strip().startswith('['):
                collect_expression(value, path)
        for child in indexed_children[node.path]:
            collect(child, path)

    def ordered_actions(node):
        if node.tag == '{'+WF+'}Sequence':
            for child in indexed_children[node.path]:
                yield from ordered_actions(child)
        elif node.tag.startswith('{'+SAC+'}') and '.' not in local(node.tag):
            yield node

    for path, node in graph.nodes.items():
        if local(node.tag) == 'FlowDecision':
            collect_expression(node.attributes.get('Condition', ''), path)
        required = uses[path]
        available = set()
        for child in indexed_children[path]:
            for action in ordered_actions(child):
                uses[path] = set()
                collect(action, path)
                required.update(uses[path] - available)
                available.update(_definitions(action))
        uses[path] = required
        if available:
            definitions[path] = available
    return analyze_availability(data, chart_path, definitions, uses, initial=initial, known=known)
