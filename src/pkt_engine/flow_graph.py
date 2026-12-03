"""Flowchart graph for existing SAC XAML, with conservative reference rewiring."""
from dataclasses import dataclass
from collections import defaultdict
import re
from .xml_index import XmlDocument,WF,XAML,local
from .errors import EngineError
from .editing import escape

FLOW={'FlowStep','FlowDecision','FlowSwitch'}
REFERENCE = '{'+XAML+'}Reference'
NAME = '{'+XAML+'}Name'
MARKUP_REFERENCE = re.compile(r'\{([\w]+):Reference\s+(?:Name\s*=\s*)?([^{}\s,]+)\s*\}')

EDGES={'Flowchart.StartNode':'start','FlowStep.Next':'next',
       'FlowDecision.True':'true','FlowDecision.False':'false'}

@dataclass(frozen=True)
class Edge:
    source: str
    label: str
    target: str
    reference_path: str | None
    reference_attribute: str | None = None

@dataclass
class Graph:
    chart_path: str
    nodes: dict
    edges: list[Edge]
    diagnostics: list[dict]


def read_graph(data: bytes, chart_path: str) -> Graph:
    doc=XmlDocument(data)
    chart=doc.by_path.get(chart_path)
    if chart is None or chart.tag!='{'+WF+'}Flowchart':
        raise EngineError('Flowchart path required')
    scoped = []
    nested = None
    for node in doc.nodes:
        if not node.path.startswith(chart_path+'/'):
            continue
        if nested and node.path.startswith(nested+'/'):
            continue
        nested = node.path if node.tag == '{'+WF+'}Flowchart' else None
        scoped.append(node)
    nodes={}; names={}; edges=[]; diagnostics=[]
    for node in scoped:
        if local(node.tag) in FLOW and node.tag.startswith('{'+WF+'}'):
            nodes[node.path]=node
            name=node.attributes.get('{'+XAML+'}Name')
            if name:
                if name in names: diagnostics.append({'code':'DUPLICATE_NAME','path':node.path,'name':name})
                names[name]=node.path
    def refer(source, label, location, name, attribute=None):
        target = names.get(name)
        if target is None:
            diagnostics.append({'code':'REFERENCE_MISSING','path':location,'name':name})
        else:
            edges.append(Edge(source, label, target, location, attribute))

    for owner in [chart, *nodes.values()]:
        for prop, value in owner.attributes.items():
            label = EDGES.get(local(owner.tag)+'.'+prop)
            match = MARKUP_REFERENCE.fullmatch(value) if label else None
            if match and owner.namespaces.get(match[1]) == XAML:
                refer(owner.path, label, owner.path, match[2], prop)
    for prop in scoped:
        label=EDGES.get(local(prop.tag)) if prop.tag.startswith('{'+WF+'}') else None
        if not label or not prop.path.startswith(chart_path+'/'):continue
        owner=doc.by_path.get(prop.parent)
        if owner is None or (owner.path != chart_path and owner.path not in nodes):continue
        source=chart_path if owner.path==chart_path else owner.path
        for child_path in prop.children:
            child=doc.by_path[child_path]
            if child.tag == REFERENCE:
                refer(source, label, child.path, child.attributes.get('Name', child.text.strip()),
                      'Name' if 'Name' in child.attributes else None)
            elif child.path in nodes:
                edges.append(Edge(source,label,child.path,None))
    adjacency=defaultdict(list)
    for edge in edges:adjacency[edge.source].append(edge.target)
    seen = set()
    active = set()
    stack = [(chart_path, False)]
    while stack:
        path, leaving = stack.pop()
        if leaving:
            active.remove(path)
        elif path in active:
            diagnostics.append({'code': 'CYCLE', 'path': path})
        elif path not in seen:
            seen.add(path)
            active.add(path)
            stack.append((path, True))
            stack.extend((target, False) for target in reversed(adjacency[path]))
    for path in nodes:
        if path not in seen:diagnostics.append({'code':'UNREACHABLE','path':path})
    return Graph(chart_path,nodes,edges,diagnostics)


def rewire_reference(data: bytes, chart_path: str, source_path: str,
                     label: str, target_name: str) -> bytes:
    """Change an existing x:Reference only; no new graph syntax is invented."""
    graph=read_graph(data,chart_path)
    doc=XmlDocument(data)
    if not doc.editable:
        raise EngineError('Flowchart edits require UTF-8')
    matches=[e for e in graph.edges if e.source==source_path and e.label==label and e.reference_path]
    if len(matches)!=1:raise EngineError('Exactly one existing reference edge required')
    targets=[n for n in graph.nodes.values() if n.attributes.get('{'+XAML+'}Name')==target_name]
    if len(targets)!=1:raise EngineError('Unique target x:Name required')
    match = matches[0]
    ref = doc.by_path[match.reference_path]
    value = target_name
    if match.reference_attribute:
        a, b = ref.spans[match.reference_attribute]
        if ref.tag != REFERENCE:
            previous = ref.attributes[match.reference_attribute]
            markup = MARKUP_REFERENCE.fullmatch(previous)
            value = previous[:markup.start(2)]+target_name+previous[markup.end(2):]
    else:
        a, b = ref.start_end, ref.text_end
        if b'<' in data[a:b]:
            raise EngineError('Mixed reference text is unsupported')
    result = data[:a]+escape(value, bool(match.reference_attribute))+data[b:]
    next_graph=read_graph(result,chart_path)
    if any(d['code'] in ('REFERENCE_MISSING','CYCLE') for d in next_graph.diagnostics):
        raise EngineError('Rewire introduces missing reference or cycle')
    return result
