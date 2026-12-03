"""Read-only validation of observed SAC/XAML contracts and package metadata."""
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from pathlib import PurePosixPath
import re
from struct import unpack_from

from .activity_factory import native_arguments
from .errors import EngineError
from .flow_analysis import analyze_native_availability
from .flow_graph import read_graph
from .xml_index import SAC, WF, XAML, local

X = '{'+XAML+'}'
TARGET_TYPES = ('SurfaceTarget', 'ElevationTarget', 'OffsetTarget')
SURFACE_MODES = {'DeltaXOnSurface': ('DeltaX4','SurfaceTarget4'), 'SlopeToSurface': ('Slope3','SurfaceTarget3')}
IDENTIFIER = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
REFERENCE = re.compile(r'\[([A-Za-z_][A-Za-z0-9_]*)\]')


def expression_issue(value):
    """Find unbalanced delimiters in explicit bracketed VB, ignoring string literals."""
    value = value.strip()
    if not value.startswith('['):
        return None
    stack = []
    in_string = False
    pairs = {')':'(', ']':'[', '}':'{'}
    for token in value:
        if token == '"':
            in_string = not in_string
        elif not in_string:
            if token in '([{':
                stack.append(token)
            elif token in pairs and (not stack or stack.pop() != pairs[token]):
                return 'unmatched delimiter'
    if in_string or stack:
        return 'unterminated string or delimiter'
    return None if value.endswith(']') else 'unexpected text after expression'


def _equivalent(model, left, right):
    if model in ('Double','Int32'):
        try:
            return Decimal(left.strip()) == Decimal(right.strip())
        except InvalidOperation:
            return False
    if model == 'Boolean':
        return left.strip().casefold() == right.strip().casefold()
    return left == right


def _valid_literal(kind, value):
    if kind == 'Boolean':
        return value.strip().casefold() in ('true','false')
    if kind not in ('Double','Int32'):
        return True
    if kind == 'Int32':
        text = value.strip()
        return bool(re.fullmatch(r'[+-]?[0-9]{1,10}', text)) and -(2**31) <= int(text) < 2**31
    try:
        return Decimal(value.strip()).is_finite()
    except InvalidOperation:
        return False


def _binary_kind(data):
    if len(data) < 64 or data[:2] != b'MZ':
        return 'unknown'
    read = lambda fmt, offset: unpack_from(fmt, data, offset)[0]
    pe = read('<I', 60)
    if pe+24 > len(data) or data[pe:pe+4] != b'PE\0\0':
        return 'unknown'
    optional = pe+24
    length = read('<H', pe+20)
    if length < 2 or optional+length > len(data):
        return 'unknown'
    magic = read('<H', optional)
    directory = {0x10b:96,0x20b:112}.get(magic)
    if directory is None:
        return 'unknown'
    clr = directory+14*8
    return 'pe_clr' if length >= clr+8 and read('<I',optional+clr) and read('<I',optional+clr+4) else 'pe'


def audit_package(package, documents, emit):
    dll = {name: {'sha256': sha256(data).hexdigest(), 'size':len(data), 'format':_binary_kind(data)}
           for name,data in package.entries.items() if name.lower().endswith('.dll')}
    cfg = {}
    atc_links = []
    params = defaultdict(list)
    for member, doc in documents.items():
        suffix = PurePosixPath(member).suffix.lower()
        if suffix == '.cfg':
            fields = {local(n.tag):n.text.strip() for n in doc.nodes if n.parent
                      and local(doc.by_path[n.parent].tag) == 'CreatedWith'
                      and local(n.tag) in ('ProductName','Version','VersionNumber')}
            cfg[member] = fields
            if not fields.get('VersionNumber'):
                emit('CFG_VERSION_UNAVAILABLE',member,'/0','CreatedWith.VersionNumber was not found','warning')
        elif suffix == '.atc':
            for n in doc.nodes:
                if local(n.tag) == 'DotNetClass' and n.attributes.get('Assembly'):
                    atc_links.append({'member':member, 'class':n.text.strip(), 'assembly':n.attributes['Assembly']})
                if n.parent and local(doc.by_path[n.parent].tag) == 'Params':
                    params[PurePosixPath(member).stem].append((member,n))
    charts = []
    for member, doc in documents.items():
        if not member.lower().endswith('.xaml'):
            continue
        root = doc.nodes[0]
        inputs = {}
        for node in doc.nodes:
            if node.tag != X+'Property':
                continue
            match = re.fullmatch(r'InArgument\([^:()]+:([^()]+)\)', node.attributes.get('Type',''))
            name = node.attributes.get('Name','')
            if match:
                inputs[name.casefold()] = match[1],node
            if not IDENTIFIER.fullmatch(name):
                emit('DECLARATION_IDENTIFIER_INVALID',member,node.path,f'Invalid parameter identifier {name!r}','warning')
        defaults = {local(key).split('.',1)[1].casefold():value for key,value in root.attributes.items()
                    if local(key).startswith('Subassembly.')}
        for identifier, value in defaults.items():
            named = inputs.get(identifier)
            if not named:
                # Legacy outputs and InOut properties may have defaults too.
                continue
            kind,node = named
            if not value.lstrip().startswith(('[','{')) and not _valid_literal(kind, value):
                emit('PARAMETER_LITERAL_INVALID',member,node.path,f'Invalid literal default for {kind} {identifier}')
            if kind in TARGET_TYPES and value.lstrip().startswith('[new Preview'):
                preview = re.match(r'\[new Preview(\w+)\("([^"]+)"',value)
                if not preview or preview[1] != kind or preview[2].casefold() != identifier:
                    emit('TARGET_PREVIEW_BINDING_MISMATCH',member,node.path,
                         f'Preview constructor does not match {kind} {identifier}')
        for atc_member, node in params[PurePosixPath(member).stem]:
            key = local(node.tag).casefold()
            known = inputs.get(key)
            if not known:
                emit('ATC_INPUT_NOT_VERIFIED',atc_member,node.path,
                     f'No matching observed XAML input for {local(node.tag)}','warning')
                continue
            kind, _ = known
            if kind in ('Double','Int32','Boolean','String') and not node.children:
                expected_types = {'Double':{'double'},'Int32':{'long','int'},'Boolean':{'bool','boolean','long'},'String':{'string'}}
                if node.attributes.get('DataType','').casefold() not in expected_types[kind]:
                    emit('PARAMETER_MIRROR_TYPE_MISMATCH',atc_member,node.path,f'ATC DataType differs from XAML {kind}')
                if key in defaults and not _equivalent(kind,defaults[key],node.text):
                    emit('PARAMETER_MIRROR_DEFAULT_MISMATCH',atc_member,node.path,'ATC scalar differs from XAML default')

        for node in doc.nodes:
            tag = local(node.tag)
            values = []
            if tag in ('InArgument','OutArgument','InOutArgument') and node.tag.startswith('{'+WF+'}'):
                values.append(node.text)
            if tag == 'FlowDecision':
                values.append(node.attributes.get('Condition',''))
            if node.tag == '{'+WF+'}Variable':
                values.append(node.attributes.get('Default',''))
            for issue in sorted({issue for value in values if (issue := expression_issue(value))}):
                emit('VB_EXPRESSION_UNBALANCED',member,node.path,issue,'warning')
            if (node.tag.startswith('{'+SAC+'}') and tag in ('CreatePoint','CreateAuxPoint')
                    and (required := SURFACE_MODES.get(node.attributes.get('Positioning')))):
                try:
                    args = native_arguments(doc,node)
                except EngineError as exc:
                    emit('NATIVE_ARGUMENTS_INVALID',member,node.path,str(exc))
                    continue
                for key in required:
                    if key not in args:
                        emit('SURFACE_ARGUMENT_MISSING',member,node.path,f'Missing {key}')
                        continue
                    argument = args[key]
                    expected = 'SurfaceTarget' if key.startswith('SurfaceTarget') else 'Double'
                    actual = argument.attributes.get(X+'TypeArguments', '').rsplit(':',1)[-1]
                    if argument.tag != '{'+WF+'}InArgument' or actual != expected:
                        emit('SURFACE_ARGUMENT_TYPE_MISMATCH',member,argument.path,
                             f'{key} must be a native InArgument of type {expected}')
                    if key.startswith('SurfaceTarget'):
                        reference = REFERENCE.fullmatch(argument.text.strip())
                        if reference and inputs.get(reference[1].casefold(),(None,None))[0] != 'SurfaceTarget':
                            emit('SURFACE_TARGET_NOT_VERIFIED',member,argument.path,
                                 f'{reference[1]} is not a declared SurfaceTarget input','warning')
            if node.tag == '{'+WF+'}Flowchart':
                graph = read_graph(doc.buffer,node.path)
                for diagnostic in graph.diagnostics:
                    emit('FLOW_'+diagnostic['code'],member,diagnostic['path'],
                         'Flowchart topology diagnostic','warning',chart=node.path,
                         **{k:v for k,v in diagnostic.items() if k not in ('code','path')})
                try:
                    found = analyze_native_availability(doc.buffer,node.path)
                except EngineError as exc:
                    emit('PATH_ANALYSIS_UNAVAILABLE',member,node.path,str(exc),'warning')
                    found = []
                for d in found:
                    emit('PATH_'+d['code'],member,d['path'],f'Symbol {d["target"]} ({d["kind"]})',
                         'warning',target=d['target'],kind=d['kind'],chart=node.path)
                charts.append({'member':member,'path':node.path,'nodes':len(graph.nodes),
                               'edges':len(graph.edges),'diagnostics':len(graph.diagnostics)+len(found)})
    companions = defaultdict(dict)
    for name, data in package.entries.items():
        path = PurePosixPath(name)
        if path.suffix.lower() in ('.xaml','.atc','.cfg','.dll'):
            companions[str(path.with_suffix(''))][path.suffix.lower()[1:]] = {
                'member': name, 'sha256': sha256(data).hexdigest(),
            }
    return {'cfg':cfg,'assemblies':atc_links,'binaries':dll,'charts':charts,
            'companions_by_stem':dict(companions),
            'compiled_sync':'not_verified' if dll else 'no_dll_member'}
