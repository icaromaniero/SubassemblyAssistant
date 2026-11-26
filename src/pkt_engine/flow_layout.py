"""Visual-only organizer for native SAC/WF Flowcharts."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from itertools import combinations, pairwise
from math import isfinite
from statistics import median_low

from .editing import patch_xml
from .errors import EngineError
from .flow_graph import EDGES, Edge, read_graph
from .inventory import PRESENTATION, VIEW
from .layout_geometry import Box, compact, find_route
from .xml_index import WF, XAML, XmlDocument, local

CONNECTORS = {'start': 'ConnectorLocation', 'next': 'ConnectorLocation',
              'true': 'TrueConnector', 'false': 'FalseConnector'}
VIEW_STATE = '{'+PRESENTATION+'}WorkflowViewStateService.ViewState'
KEY = '{'+XAML+'}Key'
TYPES = {'ShapeLocation': '{'+VIEW+'}Point', 'ShapeSize': '{'+VIEW+'}Size',
         'Width': '{'+XAML+'}Double', 'Height': '{'+XAML+'}Double'}
TYPES.update({key: '{'+VIEW+'}PointCollection' for key in CONNECTORS.values()})
MARGIN = 36
CLEARANCE = 8


@dataclass(frozen=True)
class Layout:
    boxes: dict[str, Box]
    routes: dict[Edge, tuple]
    diagnostics: tuple[dict, ...]


def _number(text):
    try:
        value = float(text)
    except ValueError as exc:
        raise EngineError(f'Unsupported visual coordinate: {text!r}') from exc
    if not isfinite(value) or abs(value) > 1e9:
        raise EngineError(f'Visual coordinate outside supported range: {text!r}')
    return value


def _point(text):
    parts = text.split(',')
    if len(parts) != 2:
        raise EngineError(f'Expected native coordinate pair: {text!r}')
    return tuple(map(_number, parts))


def _visual_fields(doc, owner):
    states = [doc.by_path[p] for p in owner.children if doc.by_path[p].tag == VIEW_STATE]
    if len(states) != 1:
        raise EngineError(f'Expected one native WorkflowViewStateService.ViewState on {owner.path}')
    state = states[0]
    dictionaries = [doc.by_path[p] for p in state.children]
    if len(dictionaries) != 1 or dictionaries[0].tag != (
            '{clr-namespace:System.Collections.Generic;assembly=mscorlib}Dictionary'):
        raise EngineError(f'Unsupported view-state dictionary on {owner.path}')
    fields = {}
    for path in dictionaries[0].children:
        node = doc.by_path[path]
        key = node.attributes.get(KEY)
        if key in TYPES:
            if node.tag != TYPES[key] or key in fields or node.self_closing or node.children:
                raise EngineError(f'Invalid native {key} at {node.path}')
            fields[key] = node
    return fields


def _require(fields, path, key):
    if key not in fields[path]:
        raise EngineError(f'Missing native {key} on {path}')
    return fields[path][key]


def _read(data, chart_path):
    doc = XmlDocument(data)
    graph = read_graph(data, chart_path)
    owners = {chart_path: doc.by_path[chart_path], **graph.nodes}
    for path, node in owners.items():
        if local(node.tag) == 'FlowSwitch':
            raise EngineError(f'Unsupported FlowSwitch.Cases/Default connector metadata on {path}')
    if graph.diagnostics:
        raise EngineError(f'Flowchart must be reachable and unambiguous: {graph.diagnostics[:6]}')
    counts = Counter((edge.source, edge.label) for edge in graph.edges)
    for path, node in owners.items():
        for prop, label in EDGES.items():
            owner, attr = prop.split('.')
            if owner == local(node.tag):
                elements = [doc.by_path[p] for p in node.children
                            if doc.by_path[p].tag == '{'+WF+'}'+prop]
                # Empty property elements represent a disconnected port.
                actual = (attr in node.attributes) + sum(bool(el.children or el.text.strip()) for el in elements)
                if (actual != counts[path, label] or actual > 1
                        or any(len(el.children) > 1 for el in elements)):
                    raise EngineError(f'Unsupported or ambiguous native {prop} on {path}')
    fields = {p: _visual_fields(doc, node) for p, node in owners.items()}
    boxes = {}
    routes = {}
    for path in owners:
        x, y = _point(_require(fields, path, 'ShapeLocation').text)
        w, h = _point(_require(fields, path, 'ShapeSize').text)
        if w <= 0 or h <= 0:
            raise EngineError(f'Nonpositive ShapeSize on {path}')
        boxes[path] = Box(x, y, w, h)
    for edge in graph.edges:
        route = tuple(map(_point, _require(fields, edge.source, CONNECTORS[edge.label]).text.split()))
        if len(route) < 2:
            raise EngineError(f'Connector requires at least two points on {edge.source} ({edge.label})')
        routes[edge] = route
    return doc, graph, fields, boxes, routes


def _diagnostics(boxes, routes):
    for (p, a), (q, b) in combinations(boxes.items(), 2):
        if a.overlaps(b):
            yield {'code': 'NODE_OVERLAP', 'nodes': [p, q]}
    for edge, route in routes.items():
        segments = list(pairwise(route))
        info = {'source': edge.source, 'target': edge.target, 'label': edge.label}
        if any(a[0] != b[0] and a[1] != b[1] for a, b in segments):
            yield {'code': 'NON_ORTHOGONAL_CONNECTOR', **info}
        if not boxes[edge.source].on_perimeter(route[0]) or not boxes[edge.target].on_perimeter(route[-1]):
            yield {'code': 'CONNECTOR_ENDPOINT_MISMATCH', **info}
        for path, box in boxes.items():
            if any(box.intersects(a, b) for a, b in segments):
                yield {'code': 'CONNECTOR_HITS_NODE', 'node': path, **info}


def inspect_layout(data, chart_path):
    """Read shape boxes, connector polylines and visual collision diagnostics."""
    _, _, _, boxes, routes = _read(data, chart_path)
    return Layout(boxes, routes, tuple(_diagnostics(boxes, routes)))


def _hierarchy(selected, edges, boxes):
    parents = defaultdict(list)
    for edge in edges:
        if edge.source in selected and edge.target in selected:
            parents[edge.target].append(edge)
    try:
        order = TopologicalSorter({p: [e.source for e in parents[p]]
                                  for p in boxes if p in selected}).static_order()
        ranks = {}
        rows = defaultdict(list)
        for path in order:
            rank = max((ranks[e.source]+1 for e in parents[path]), default=0)
            ranks[path] = rank
            rows[rank].append(path)
    except CycleError as exc:
        raise EngineError('Visual layout requires an acyclic graph') from exc
    lanes = {}
    placed = {}
    stride = max(boxes[p].width for p in selected)+72
    y = 0
    for rank in sorted(rows):
        occupied = set()
        preferences = {}
        for path in rows[rank]:
            options = [lanes[e.source] - (e.label == 'true') for e in parents[path]]
            preferences[path] = median_low(options) if options else 0
        # A True branch stays left of the follow-up False branch when they share a rank.
        for path in sorted(rows[rank], key=preferences.get):
            lane = preferences[path]
            while lane in occupied:
                lane += 1
            occupied.add(lane)
            lanes[path] = lane
            old = boxes[path]
            placed[path] = Box(lane*stride-old.width/2, y, old.width, old.height)
        y += max(boxes[p].height for p in rows[rank])+76
    return placed


def _move_group(placed, fixed, fixed_routes, origin):
    left = min(box.x for box in placed.values())
    top = min(box.y for box in placed.values())
    dx, dy = origin[0]-left, origin[1]-top
    moved = {p: box.move(dx, dy) for p, box in placed.items()}
    hit = (any(a.overlaps(b.padded(18)) for a in moved.values() for b in fixed.values())
           or any(a.padded(18).intersects(p, q) for a in moved.values()
                  for route in fixed_routes.values() for p, q in pairwise(route)))
    if hit:
        occupied = [box.right for box in fixed.values()]
        occupied.extend(x for route in fixed_routes.values() for x, _ in route)
        new_left = max(occupied)+MARGIN
        if new_left > origin[0]:
            moved = {p: box.move(new_left-origin[0], 0) for p, box in moved.items()}
    return moved


def _convergence_channels(edges, boxes):
    """Separate long incoming routes before the final approach to a shared join."""
    by_target = defaultdict(list)
    for edge in edges:
        if edge.label == 'next' and boxes[edge.target].y-boxes[edge.source].bottom >= 150:
            by_target[edge.target].append(edge)
    groups = [sorted(group, key=lambda e: (boxes[e.source].y, boxes[e.source].x, e.source))
              for group in by_target.values() if len(group) >= 2]
    return groups, max(map(len, groups), default=0)


def _route_edge(edge, boxes, obstacles, channel=None):
    source = boxes[edge.source]
    target = boxes[edge.target]
    if edge.label == 'true':
        start, direction = (source.x, source.center[1]), (-1, 0)
    elif edge.label == 'false':
        start, direction = (source.right, source.center[1]), (1, 0)
    else:
        start, direction = (source.center[0], source.bottom), (0, 1)
    end = target.center[0], target.y
    # Leave the source perimeter and enter the target from above.
    lead = (start[0]+direction[0]*CLEARANCE, start[1]+direction[1]*CLEARANCE)
    approach = end[0], end[1]-CLEARANCE
    if channel is None:
        return compact((start, *find_route(lead, approach, obstacles), end))
    x, y = channel
    exit_lane, enter_lane = (x, lead[1]), (x, y)
    return compact((start, *find_route(lead, exit_lane, obstacles),
                    *find_route(enter_lane, approach, obstacles), end))


def _fmt(value):
    formatted = format(value, '.12f').rstrip('0').rstrip('.')
    return '0' if formatted == '-0' else formatted


def _pair(a):
    return ','.join(map(_fmt, a))


def organize_flowchart(data, chart_path, *, nodes=None):
    """Organize one chart. With nodes, move just those paths and route incident edges."""
    doc, graph, fields, boxes, routes = _read(data, chart_path)
    if not doc.editable:
        raise EngineError('Flowchart layout editing requires UTF-8')
    full = nodes is None
    selected = set(boxes) if full else set(nodes)
    if not selected or (not full and not selected <= graph.nodes.keys()):
        raise EngineError('Provide at least one valid flow node path in the selected chart')
    affected = {edge for edge in routes if edge.source in selected or edge.target in selected}
    fixed_boxes = {p: box for p, box in boxes.items() if p not in selected}
    fixed_routes = {e: route for e, route in routes.items() if e not in affected}
    placed = _hierarchy(selected, graph.edges, boxes)
    groups, lane_count = _convergence_channels(graph.edges, placed) if full else ([], 0)
    origin = ((MARGIN+10*lane_count, MARGIN) if full else
              (min(boxes[p].x for p in selected), min(boxes[p].y for p in selected)))
    moved = _move_group(placed, fixed_boxes, fixed_routes, origin)
    candidate_boxes = {**boxes, **moved}
    candidate_routes = dict(routes)
    obstacles = [box.padded(CLEARANCE) for box in candidate_boxes.values()]
    left = min(box.x for box in candidate_boxes.values())
    channels = {edge: (left-12-10*(len(group)-index),
                       candidate_boxes[edge.target].y-14-index*min(6, 40/len(group)))
                for group in groups for index, edge in enumerate(group)}
    for edge in routes:
        if edge in affected:
            candidate_routes[edge] = _route_edge(edge, candidate_boxes, obstacles, channels.get(edge))

    # Local mode leaves pre-existing conflicts among wholly unselected items in place.
    relevant = [d for d in _diagnostics(candidate_boxes, candidate_routes)
                if full or selected.intersection([*d.get('nodes', ()), d.get('node'),
                                                   d.get('source'), d.get('target')])]
    if relevant:
        raise EngineError(f'Visual conflicts after layout: {relevant[:6]}')
    patches = []

    def update(field, value):
        if field.text != value:
            patches.append(dict(path=field.path, expected=field.text, value=value, text=True))

    for path, box in moved.items():
        update(fields[path]['ShapeLocation'], _pair((box.x, box.y)))
        update(fields[path]['ShapeSize'], _pair((box.width, box.height)))
    for edge, route in candidate_routes.items():
        if edge in affected:
            update(fields[edge.source][CONNECTORS[edge.label]], ' '.join(map(_pair, route)))
    extent = {
        'Width': max(max(box.right for box in candidate_boxes.values()),
                     max((x for route in candidate_routes.values() for x, _ in route), default=0))+MARGIN,
        'Height': max(max(box.bottom for box in candidate_boxes.values()),
                      max((y for route in candidate_routes.values() for _, y in route), default=0))+MARGIN,
    }
    for key, value in extent.items():
        if key in fields[chart_path]:
            field = fields[chart_path][key]
            update(field, _fmt(value if full else max(value, _number(field.text))))
    return patch_xml(data, patches)
