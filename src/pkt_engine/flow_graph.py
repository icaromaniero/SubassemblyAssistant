"""Flowchart graph for existing SAC XAML, with conservative reference rewiring."""
from dataclasses import dataclass
from collections import defaultdict
from .xml_index import XmlDocument,WF,XAML,local
from .errors import EngineError
from .editing import escape

FLOW={'FlowStep','FlowDecision','FlowSwitch'}
EDGES={'Flowchart.StartNode':'start','FlowStep.Next':'next',
       'FlowDecision.True':'true','FlowDecision.False':'false'}

@dataclass(frozen=True)
class Edge:
    source: str
    label: str
    target: str
    reference_path: str | None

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
    for prop in scoped:
        label=EDGES.get(local(prop.tag)) if prop.tag.startswith('{'+WF+'}') else None
        if not label or not prop.path.startswith(chart_path+'/'):continue
        owner=doc.by_path.get(prop.parent)
        if owner is None or (owner.path != chart_path and owner.path not in nodes):continue
        source=chart_path if owner.path==chart_path else owner.path
        for child_path in prop.children:
            child=doc.by_path[child_path]
            if child.tag=='{'+XAML+'}Reference':
                target=names.get(child.text.strip())
                if target is None:
                    diagnostics.append({'code':'REFERENCE_MISSING','path':child.path,'name':child.text.strip()})
                else:edges.append(Edge(source,label,target,child.path))
            elif child.path in nodes:
                edges.append(Edge(source,label,child.path,None))
    adjacency=defaultdict(list)
    for edge in edges:adjacency[edge.source].append(edge.target)
    seen=set();active=set()
    def visit(path):
        if path in active:
            diagnostics.append({'code':'CYCLE','path':path});return
        if path in seen:return
        seen.add(path);active.add(path)
        for target in adjacency[path]:visit(target)
        active.remove(path)
    visit(chart_path)
    for path in nodes:
        if path not in seen:diagnostics.append({'code':'UNREACHABLE','path':path})
    return Graph(chart_path,nodes,edges,diagnostics)


def rewire_reference(data: bytes, chart_path: str, source_path: str,
                     label: str, target_name: str) -> bytes:
    """Change an existing x:Reference only; no new graph syntax is invented."""
    graph=read_graph(data,chart_path)
    doc=XmlDocument(data)
    matches=[e for e in graph.edges if e.source==source_path and e.label==label and e.reference_path]
    if len(matches)!=1:raise EngineError('Exactly one existing reference edge required')
    targets=[n for n in graph.nodes.values() if n.attributes.get('{'+XAML+'}Name')==target_name]
    if len(targets)!=1:raise EngineError('Unique target x:Name required')
    ref=doc.by_path[matches[0].reference_path]
    a,b=ref.start_end,ref.text_end
    if b'<' in data[a:b]:raise EngineError('Mixed reference text is unsupported')
    result=data[:a]+escape(target_name)+data[b:]
    next_graph=read_graph(result,chart_path)
    if any(d['code'] in ('REFERENCE_MISSING','CYCLE') for d in next_graph.diagnostics):
        raise EngineError('Rewire introduces missing reference or cycle')
    return result
