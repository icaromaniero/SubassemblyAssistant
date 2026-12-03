"""Initial structural checks, deliberately distinct from Autodesk execution."""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from .errors import EngineError
from .xml_index import XmlDocument, XML_MEMBERS, XAML, WF, SAC, local
from .inventory import scope, reference_records, POINT_TYPES, LINK_TYPES


def validate_package(package, *, deep=False):
    diagnostics = []
    def emit(code, member, path, message, severity='error', **extra):
        diagnostics.append(dict(code=code,severity=severity,member=member,path=path,message=message,**extra))

    documents = {}
    for member, data in package.entries.items():
        if PurePosixPath(member).suffix.lower() in XML_MEMBERS:
            try:
                documents[member] = XmlDocument(data)
            except EngineError as exc:
                emit('XML_INVALID',member,None,str(exc))
    xamls = [n for n in package.entries if n.lower().endswith('.xaml')]
    if not xamls:
        emit('XAML_MISSING',None,None,'No XAML workflow found')
    if len(xamls) > 1:
        emit('MULTIPLE_XAML',None,None,'Multiple workflows; each is checked independently','warning')
    for member, doc in documents.items():
        if not member.lower().endswith('.xaml'):
            for n in doc.nodes:
                if local(n.tag) == 'DotNetClass' and 'Assembly' in n.attributes:
                    target = n.attributes['Assembly']
                    if target not in package.entries:
                        emit('PACKAGE_REFERENCE_MISSING',member,n.path,f'Assembly member not found: {target}')
            continue
        if doc.nodes[0].tag != '{' + WF + '}Activity':
            emit('XAML_ROOT_UNSUPPORTED',member,'/0','Expected workflow Activity root')
        names, variables, activity_ids, parameters = defaultdict(list), defaultdict(list), defaultdict(list), defaultdict(list)
        geometry = {'point':defaultdict(list), 'link':defaultdict(list), 'shape':defaultdict(list)}
        for n in doc.nodes:
            attrs = n.attributes
            for prop,value in attrs.items():
                prefixes = []
                if prop == '{' + XAML + '}TypeArguments' or (n.tag == '{' + XAML + '}Property' and prop == 'Type'):
                    prefixes = re.findall(r'\b([A-Za-z_]\w*):[A-Za-z_]',value)
                if prop == '{http://schemas.openxmlformats.org/markup-compatibility/2006}Ignorable':
                    prefixes = value.split()
                for prefix in sorted(set(prefixes)):
                    if prefix not in n.namespaces:
                        emit('NAMESPACE_PREFIX_MISSING',member,n.path,f'Undeclared prefix in {prop}: {prefix}')
            if '{' + XAML + '}Name' in attrs:
                names[(scope(doc,n,True),attrs['{' + XAML + '}Name'])].append(n)
            if n.tag == '{' + WF + '}Variable':
                variables[(scope(doc,n),attrs.get('Name',''))].append(n)
            if n.tag == '{' + XAML + '}Property':
                parameters[(n.parent,attrs.get('Name',''))].append(n)
            if n.tag.startswith('{' + SAC + '}'):
                if 'ActivityId' in attrs:
                    activity_ids[attrs['ActivityId']].append(n)
                for kind, prop, types in [('point','PointNumber',POINT_TYPES),('link','LinkNumber',LINK_TYPES),('shape','ShapeNumber',{'CreateShape'})]:
                    if local(n.tag) in types and prop in attrs:
                        geometry[kind][attrs[prop]].append(n)
                if local(n.tag) == 'StripSurfaceActivity':
                    for prop in ['StartPointName','EndPointName']:
                        if prop in attrs and not attrs[prop].startswith('{'):
                            geometry['point'][attrs[prop]].append(n)
                if attrs.get('AutoLink','').lower() == 'true':
                    value = attrs.get('AutoLinkGeometryName','')
                    if value and not value.startswith('{'):
                        geometry['link'][value].append(n)
            if n.tag == '{' + WF + '}Flowchart.StartNode' and len(n.children) > 1:
                emit('FLOW_START_MULTIPLE',member,n.path,'StartNode must have at most one value')
        for groups, code in [(names,'XAML_NAME_DUPLICATE'),(variables,'VARIABLE_DUPLICATE'),
                             (parameters,'PARAMETER_DUPLICATE'),(activity_ids,'ACTIVITY_ID_DUPLICATE')]:
            for key,nodes in groups.items():
                if len(nodes)>1:
                    emit(code,member,nodes[0].path,f'Duplicate identifier: {key}',occurrences=[n.path for n in nodes])
        for kind, groups in geometry.items():
            reused = {key:[n.path for n in nodes] for key,nodes in groups.items() if len(nodes)>1}
            if reused:
                emit('GEOMETRY_ID_REUSED',member,'/0',f'Reused {kind} IDs; execution paths not analyzed','warning',identifiers=reused)
        for ref in reference_records(member,doc):
            if ref['kind'] == 'xaml':
                matches = names.get((ref['scope'],ref['target']),[])
                if not matches:
                    emit('XAML_REFERENCE_MISSING',member,ref['path'],f'Unknown x:Reference: {ref["target"]}')
                elif len(matches) == 1:
                    parent = doc.by_path.get(ref.get('parent'))
                    flow_elements = {'{' + WF + '}' + t for t in ['Flowchart.StartNode','FlowStep.Next','FlowDecision.True','FlowDecision.False']}
                    flow_attributes = {('{' + WF + '}' + owner,prop) for owner,prop in [
                        ('Flowchart','StartNode'),('FlowStep','Next'),('FlowDecision','True'),('FlowDecision','False')]}
                    flow_property = parent and (parent.tag in flow_elements or (parent.tag,ref['property']) in flow_attributes)
                    if flow_property and matches[0].tag not in {'{' + WF + '}' + t for t in ['FlowStep','FlowDecision','FlowSwitch']}:
                        emit('FLOW_REFERENCE_TYPE',member,ref['path'],'Flow edge points to a non-flow node')
            elif ref['target'] not in geometry[ref['kind']]:
                emit('GEOMETRY_REFERENCE_MISSING',member,ref['path'],f'Unknown {ref["kind"]}: {ref["target"]}')
        declared = {key[1] for key in parameters} | {key[1] for key in variables}
        for groups in geometry.values():
            declared.update(groups)
        for n in doc.nodes:
            for value in list(n.attributes.values()) + [n.text]:
                if value.strip().startswith('['):
                    # A narrow warning, not a VB compiler or scope/liveness proof.
                    expression = re.sub(r'"(?:[^\"]|\"\")*"', '""', value)
                    for target in sorted(set(re.findall(r'\b([A-Za-z_]\w*)\.IsValid\b', expression))):
                        if target not in declared:
                            emit('ISVALID_SYMBOL_UNDECLARED',member,n.path,f'IsValid receiver not declared: {target}','warning')
        if any(local(n.tag) in {'ActivityBuilder','DataTemplate','ControlTemplate'} for n in doc.nodes):
            emit('NAMESCOPE_UNSUPPORTED',member,'/0','Additional template namescopes require manual review','warning')
    coverage = ['ZIP/CRC checked on read','XML syntax without execution','explicit XAML names/references',
                'variable declaration scopes','literal point/link references','ATC assembly member']
    audit = None
    if deep:
        from .deep_validation import audit_package
        audit = audit_package(package, documents, emit)
        coverage.extend(['observed XAML/ATC scalar mirrors','native preview target bindings',
                         'recognized VB delimiter balance','static symbol availability by Flowchart path',
                         'CFG version, assembly references and member fingerprints'])
    valid = not any(d['severity']=='error' for d in diagnostics)
    return {'schema_version':1,'source_sha256':package.source_sha256,'valid':valid,
            'structural_validation': 'passed_with_warnings' if valid and diagnostics else ('passed' if valid else 'failed'),
            'sac_opening':'not_tested','civil3d_execution':'not_tested',
            'diagnostics':diagnostics,
            'coverage':coverage,
            **({'audit': audit} if deep else {}),
            'not_checked':['VB compilation/types','runtime geometry/path liveness' if deep else 'geometry/path liveness',
                           'shape closure','Autodesk load/runtime',
                           'complete SAC schema','compiled DLL synchronization']}
