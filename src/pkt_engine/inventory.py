"""Evidence-based SAC inventory; counts represent serialized occurrences."""
from collections import Counter
from hashlib import sha256
from pathlib import PurePosixPath
import re

from .xml_index import XmlDocument, XML_MEMBERS, XAML, WF, SAC, local

PRESENTATION = 'http://schemas.microsoft.com/netfx/2009/xaml/activities/presentation'
VIEW = 'http://schemas.microsoft.com/winfx/2006/xaml/presentation'
POINT_TYPES = {'CreatePoint', 'CreateAuxPoint', 'AuxIntersection'}
LINK_TYPES = {'CreateLink', 'CreateAuxLink', 'LinkIntersection', 'StripSurfaceActivity'}
WF_ACTIVITIES = {'Activity','Flowchart','FlowStep','FlowDecision','FlowSwitch','Sequence','Assign','If','While','DoWhile','ForEach','Switch','WriteLine','InvokeMethod'}


def is_activity(node):
    return ((node.tag.startswith('{' + SAC + '}') and '.' not in local(node.tag))
            or node.tag.startswith('{' + WF + '}') and local(node.tag) in WF_ACTIVITIES)


def location(member, node):
    return {'member': member, 'path': node.path, 'line': node.line}


def record(member, node, **extra):
    return {**location(member, node), 'type': local(node.tag), 'qname': node.tag,
            'attributes': dict(node.attributes), **extra}


def scope(doc, node, names=False):
    """Variable collection owner; XAML names use the enclosing Activity scope."""
    current = doc.by_path.get(node.parent)
    if not names and current and local(current.tag).endswith('.Variables'):
        return current.parent or '/0'
    while current:
        if names and current.tag == '{' + WF + '}Activity':
            return current.path
        current = doc.by_path.get(current.parent)
    return '/0'


def reference_records(member, doc):
    records = []
    for n in doc.nodes:
        if n.tag == '{' + XAML + '}Reference':
            records.append({**location(member, n), 'target': n.attributes.get('Name', n.text.strip()),
                            'kind': 'xaml', 'scope': scope(doc, n, True), 'property': '#text', 'parent': n.parent})
        for attr, value in n.attributes.items():
            m = re.fullmatch(r'\{([\w]+):Reference\s+(?:Name\s*=\s*)?([^{}\s,]+)\s*\}', value)
            if m and n.namespaces.get(m[1]) == XAML:
                records.append({**location(member, n), 'target': m[2], 'kind': 'xaml',
                                'scope': scope(doc, n, True), 'property': attr, 'parent': n.path})
            if n.tag.startswith('{' + SAC + '}'):
                if attr in {'FromPoint','StartPoint','EndPoint'} and re.fullmatch(r'A?P\d+', value):
                    records.append({**location(member, n), 'target': value, 'kind': 'point', 'property': attr})
                if attr == 'Links':
                    for target in value.split(','):
                        if re.fullmatch(r'AL?\d+|L\d+', target.strip()):
                            records.append({**location(member, n), 'target': target.strip(), 'kind': 'link', 'property': attr})
        parent = doc.by_path.get(n.parent)
        if parent and parent.tag == '{' + SAC + '}CreateShape.ComponentNames' and n.tag == '{' + XAML + '}String':
            records.append({**location(member, n), 'target': n.text.strip(), 'kind': 'link', 'property': '#text'})
    return records


def inspect_package(package):
    categories = ['parameters','targets','variables','activities','points','links','shapes',
                  'flowcharts','identifiers','references','visual_metadata']
    inv = {key: [] for key in categories}
    documents = []
    for member, data in package.entries.items():
        if PurePosixPath(member).suffix.lower() not in XML_MEMBERS:
            continue
        doc = XmlDocument(data)
        documents.append({'member': member, 'root': doc.nodes[0].tag, 'elements': len(doc.nodes),
                          'editable': doc.editable, 'offset_basis': 'original_bytes' if doc.editable else 'utf8_index_buffer',
                          'namespaces': [{'path': n.path, 'declarations_in_scope': n.namespaces}
                                         for n in doc.nodes if not n.parent or n.namespaces != doc.by_path[n.parent].namespaces]})
        if not member.lower().endswith('.xaml'):
            continue
        root = doc.nodes[0]
        for n in doc.nodes:
            short = local(n.tag)
            if n.tag == '{' + XAML + '}Property':
                name = n.attributes.get('Name')
                default_attr = next((k for k in root.attributes if local(k) == 'Subassembly.' + (name or '')), None)
                item = record(member, n, name=name, declared_type=n.attributes.get('Type'),
                              default=root.attributes.get(default_attr), default_path=root.path, default_attribute=default_attr)
                inv['parameters'].append(item)
                if re.search(r':(?:Surface|Elevation|Offset)Target\)', n.attributes.get('Type','')):
                    inv['targets'].append(item)
            if n.tag == '{' + WF + '}Variable':
                inv['variables'].append(record(member, n, scope=scope(doc,n)))
            if is_activity(n):
                inv['activities'].append(record(member, n))
            if n.tag.startswith('{' + SAC + '}'):
                if short in POINT_TYPES:
                    inv['points'].append(record(member, n, kind='auxiliary' if short != 'CreatePoint' else 'point'))
                if short == 'StripSurfaceActivity':
                    for prop in ['StartPointName','EndPointName']:
                        if prop in n.attributes and not n.attributes[prop].startswith('{'):
                            inv['points'].append(record(member,n,kind='strip_endpoint',identifier=n.attributes[prop],property=prop))
                if short in LINK_TYPES:
                    inv['links'].append(record(member, n, kind='explicit'))
                if short in POINT_TYPES and n.attributes.get('AutoLink','').lower() == 'true':
                    inv['links'].append(record(member, n, kind='autolink', identifier=n.attributes.get('AutoLinkGeometryName')))
                if short == 'CreateShape':
                    inv['shapes'].append(record(member,n))
            if n.tag == '{' + WF + '}Flowchart':
                inv['flowcharts'].append(record(member,n))
            for attr in ['{' + XAML + '}Name','ActivityId','PointNumber','LinkNumber','ShapeNumber','AutoLinkGeometryName','StartPointName','EndPointName']:
                if attr in n.attributes and not n.attributes[attr].startswith('{'):
                    inv['identifiers'].append({**location(member,n), 'kind': attr, 'value': n.attributes[attr], 'scope': scope(doc,n,True)})
            visual_attrs = {k:v for k,v in n.attributes.items() if k.startswith('{' + PRESENTATION + '}')}
            if visual_attrs or n.tag.startswith(('{' + PRESENTATION + '}', '{' + VIEW + '}')):
                inv['visual_metadata'].append(record(member,n,text=n.text,visual_attributes=visual_attrs))
        inv['references'].extend(reference_records(member,doc))
    return {'schema_version': 1, 'source_sha256': package.source_sha256,
            'members': [{'name': n, 'size': len(b), 'sha256': sha256(b).hexdigest()} for n,b in package.entries.items()],
            'documents': documents, 'counts': {k:len(v) for k,v in inv.items()}, 'inventory': inv,
            'count_semantics': 'serialized occurrences; includes autolinks; not executed geometry',
            'sac_opening': 'not_tested', 'civil3d_execution': 'not_tested'}
