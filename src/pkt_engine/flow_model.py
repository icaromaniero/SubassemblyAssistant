"""Read-only Flowchart descriptors. Graph rewrites are reserved for Sprint 03."""
from dataclasses import dataclass
from .xml_index import XmlDocument,WF,local

@dataclass(frozen=True)
class FlowNode:
    kind: str
    path: str
    xaml_name: str | None
    references: tuple[str,...]

def describe_flowcharts(data: bytes) -> list[dict]:
    doc=XmlDocument(data)
    result=[]
    for chart in doc.nodes:
        if chart.tag!='{'+WF+'}Flowchart': continue
        nodes=[]
        for node in doc.nodes:
            if not node.path.startswith(chart.path+'/'): continue
            if node.tag not in ('{'+WF+'}FlowStep','{'+WF+'}FlowDecision'): continue
            refs=tuple(child.text.strip() for child in doc.nodes
                       if child.path.startswith(node.path+'/') and local(child.tag)=='Reference')
            nodes.append(FlowNode(local(node.tag),node.path,node.attributes.get('{http://schemas.microsoft.com/winfx/2006/xaml}Name'),refs))
        result.append({'path':chart.path,'nodes':nodes,'status':'read_only'})
    return result
