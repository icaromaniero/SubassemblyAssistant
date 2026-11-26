"""Conservative lexical cloning of SAC-authored activity fragments.

No activity is synthesized: a template must exist in a real PKT. Insertion is
limited to Sequence children. See flow_edit for native Flowchart operations.
"""
from dataclasses import dataclass
from hashlib import sha256
import re

from .errors import EngineError
from .xml_index import XmlDocument, XAML, SAC, WF, local
from .editing import escape

SUPPORTED = {'CreatePoint','CreateAuxPoint','CreateAuxLink','AuxIntersection','CreateLink',
             'InternalVariableDefine','SetVariableValue','SetMarkPointActivity'}
GEOMETRY = {'PointNumber':'P', 'LinkNumber':'L', 'AutoLinkGeometryName':'L'}


@dataclass(frozen=True)
class ActivityTemplate:
    kind: str
    source_sha256: str
    member: str
    path: str
    xml: bytes
    start_tag_length: int
    namespaces: dict
    attributes: dict
    argument_types: dict
    positioning: str | None


def _member(package):
    members = [n for n in package.entries if n.lower().endswith('.xaml')]
    if len(members) != 1:
        raise EngineError('Exactly one XAML member is required')
    return members[0]


def extract_template(package, path):
    member = _member(package)
    doc = XmlDocument(package.entries[member])
    node = doc.by_path.get(path)
    if node is None or not node.tag.startswith('{'+SAC+'}') or local(node.tag) not in SUPPORTED:
        raise EngineError('No supported native activity at path')
    types = {}
    for child in doc.nodes:
        if child.path.startswith(path+'/') and '{'+XAML+'}Key' in child.attributes:
            types[child.attributes['{'+XAML+'}Key']] = child.attributes.get('{'+XAML+'}TypeArguments')
    return ActivityTemplate(local(node.tag),package.source_sha256,member,path,
                            package.entries[member][node.start:node.end],node.start_end-node.start,dict(node.namespaces),
                            dict(node.attributes),types,node.attributes.get('Positioning'))


def _qualified_span(data, node, name):
    if name not in node.spans:
        raise EngineError(f'Missing existing property: {name}')
    return node.spans[name]


def _render(template, package, properties):
    if not isinstance(properties,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in properties.items()):
        raise EngineError('Properties must be string pairs')
    source = template.xml
    # Namespace declarations are copied from the source lexical scope, not
    # invented; the fragment can then be parsed independently.
    declarations = b''.join(b' xmlns'+(b':'+p.encode() if p else b'')+b'="'+escape(u,True)+b'"'
                            for p,u in sorted(template.namespaces.items()) if p != 'xml')
    opener = template.start_tag_length-1
    if source[:opener].rstrip().endswith(b'/'):
        opener = source.rfind(b'/',0,opener)
    if opener < 0:
        raise EngineError('Invalid template fragment')
    source = source[:opener]+declarations+source[opener:]
    doc = XmlDocument(source)
    node = doc.nodes[0]
    if node.tag != '{'+SAC+'}'+template.kind:
        raise EngineError('Template provenance/type mismatch')
    if any(k not in node.attributes for k in properties):
        raise EngineError('Only existing activity attributes may be set')
    if 'Positioning' in properties and properties['Positioning'] != template.positioning:
        raise EngineError('Changing positioning requires a separate native template')
    if template.kind in ('CreatePoint','CreateAuxPoint'):
        argument_keys = set(template.argument_types)
        if not argument_keys:
            raise EngineError('Point template has no observed typed arguments')
        if any(not value for value in template.argument_types.values()):
            raise EngineError('Point argument type is missing')
    for k in properties:
        if k in ('ActivityId','PointNumber','LinkNumber','AutoLinkGeometryName','{'+XAML+'}Name'):
            raise EngineError('Identifiers are allocated by the factory')
    dest = XmlDocument(package.entries[_member(package)])
    existing = {n.attributes.get('ActivityId') for n in dest.nodes if 'ActivityId' in n.attributes}
    new_id = str(max((int(x) for x in existing if x and x.isdigit()),default=0)+1)
    changes = {'ActivityId':new_id} if 'ActivityId' in node.attributes else {}
    for key,prefix in GEOMETRY.items():
        if key in node.attributes and node.attributes[key] not in ('{x:Null}',''):
            if key == 'LinkNumber' and re.fullmatch(r'AL\d+',node.attributes[key]):
                prefix='AL'
            used = {n.attributes[key] for n in dest.nodes if key in n.attributes}
            number = max((int(v[len(prefix):]) for v in used if re.fullmatch(prefix+r'\d+',v)),default=0)+1
            changes[key] = prefix+str(number)
    if node.attributes.get('AutoLink','').lower() == 'true' and 'AutoLinkGeometryName' not in changes:
        raise EngineError('AutoLink template lacks an allocatable link ID')
    changes.update(properties)
    edits = []
    for name,value in changes.items():
        a,b = _qualified_span(source,node,name)
        edits.append((a,b,escape(value,True)))
    for a,b,v in sorted(edits,reverse=True):
        source = source[:a]+v+source[b:]
    XmlDocument(source)
    return source,changes


def insert_activity(package, template, sequence_path, properties=None):
    """Return replacement member bytes and provenance for one native clone."""
    member = _member(package)
    data = package.entries[member]
    doc = XmlDocument(data)
    parent = doc.by_path.get(sequence_path)
    if parent is None or parent.tag != '{'+WF+'}Sequence' or parent.self_closing:
        raise EngineError('Insertion requires an explicit Sequence node')
    fragment,assigned = _render(template,package,properties or {})
    # Insert immediately before the closing tag, preserving every existing byte.
    if data[parent.text_end:parent.end].startswith(b'</') is False:
        raise EngineError('Sequence closing tag unavailable')
    result = data[:parent.text_end]+fragment+data[parent.text_end:]
    XmlDocument(result)
    return {'member':member,'bytes':result,'assigned':assigned,
            'provenance':{'source_sha256':template.source_sha256,'member':template.member,
                          'path':template.path,'fragment_sha256':sha256(template.xml).hexdigest()}}
