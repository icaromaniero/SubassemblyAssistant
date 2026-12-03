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
KEY = '{'+XAML+'}Key'
TYPE_ARGUMENTS = '{'+XAML+'}TypeArguments'


def native_arguments(doc, node):
    containers = [doc.by_path[path] for path in node.children
                  if doc.by_path[path].tag == node.tag+'.Arguments']
    if len(containers) > 1:
        raise EngineError(f'Ambiguous activity arguments at {node.path}')
    arguments = {}
    for path in containers[0].children if containers else ():
        child = doc.by_path[path]
        key = child.attributes.get(KEY)
        if key is None or key in arguments:
            raise EngineError(f'Invalid or duplicate native argument key at {path}')
        arguments[key] = child
    if node.tag == '{'+SAC+'}InternalVariableDefine':
        defaults = [doc.by_path[p] for p in node.children if doc.by_path[p].tag == node.tag+'.DefaultValue']
        if defaults:
            if len(defaults) != 1 or len(defaults[0].children) != 1 or 'DefaultValue' in arguments:
                raise EngineError(f'Ambiguous InternalVariableDefine.DefaultValue at {node.path}')
            arguments['DefaultValue'] = doc.by_path[defaults[0].children[0]]
    if node.tag == '{'+SAC+'}SetVariableValue':
        for role in ('VariableName', 'VariableValue'):
            fields = [doc.by_path[p] for p in node.children if doc.by_path[p].tag == node.tag+'.'+role]
            if fields:
                if len(fields) != 1 or len(fields[0].children) != 1 or role in arguments:
                    raise EngineError(f'Ambiguous SetVariableValue.{role} at {node.path}')
                arguments[role] = doc.by_path[fields[0].children[0]]
    if node.tag == '{'+SAC+'}CreatePoint':
        for role in ('PointCodes', 'AutoLinkCodes'):
            fields = [doc.by_path[p] for p in node.children if doc.by_path[p].tag == node.tag+'.'+role]
            if len(fields) == 1 and len(fields[0].children) == 1:
                listing = doc.by_path[fields[0].children[0]]
                if local(listing.tag) == 'List' and len(listing.children) == 1:
                    item = doc.by_path[listing.children[0]]
                    if item.tag == '{'+WF+'}InArgument' and item.attributes.get(TYPE_ARGUMENTS) == 'x:String':
                        arguments[role] = item
    return arguments


def argument_edits(doc, node, values):
    """Render only text of an existing, populated, typed InArgument."""
    arguments = native_arguments(doc, node)
    edits = []
    for key, value in values.items():
        arg = arguments.get(key)
        binding = key == 'VariableName' and node.tag == '{'+SAC+'}SetVariableValue'
        expected = 'OutArgument' if binding else 'InArgument'
        if binding and not re.fullmatch(r'\[[A-Za-z_][A-Za-z_0-9]*\]', value):
            raise EngineError('VariableName requires a native [identifier] binding')
        if (arg is None or arg.tag != '{'+WF+'}'+expected or not arg.attributes.get(TYPE_ARGUMENTS)
                or arg.self_closing or arg.children or b'<' in doc.buffer[arg.start_end:arg.text_end]):
            raise EngineError(f'Argument {key} requires a populated native InArgument model')
        edits.append((arg.start_end, arg.text_end, escape(value)))
    return edits


def variable_binding_edits(doc, node, properties):
    if node.tag != '{'+SAC+'}InternalVariableDefine' or 'VariableName' not in properties:
        return []
    name = properties['VariableName']
    if not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*', name):
        raise EngineError('Expected a VB identifier for VariableName')
    bindings = [doc.by_path[p] for p in node.children if doc.by_path[p].tag == node.tag+'.Variable']
    if len(bindings) != 1 or len(bindings[0].children) != 1:
        raise EngineError('VariableName change requires a native InternalVariableDefine.Variable binding')
    binding = doc.by_path[bindings[0].children[0]]
    old_name = node.attributes.get('VariableName')
    start, end = binding.start_end, binding.text_end
    if (binding.tag != '{'+WF+'}OutArgument' or not binding.attributes.get(TYPE_ARGUMENTS)
            or binding.text.strip() != f'[{old_name}]' or binding.children or b'<' in doc.buffer[start:end]):
        raise EngineError('VariableName change requires an exact typed [name] OutArgument binding')
    return [(start, end, escape(f'[{name}]'))]


def requested_identifier(key, native, value, used):
    match = re.fullmatch(r'([A-Za-z]+)[0-9]+', native)
    if not match or not re.fullmatch(re.escape(match[1])+r'[0-9]+', value):
        raise EngineError(f'{key} must use the identifier family observed in {native!r}')
    if value.casefold() in {item.casefold() for item in used}:
        raise EngineError(f'Identifier already in use: {value}')
    return value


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
    if not doc.editable or node is None or not node.tag.startswith('{'+SAC+'}') or local(node.tag) not in SUPPORTED:
        raise EngineError('No supported native activity at path')
    types = {key: arg.attributes.get(TYPE_ARGUMENTS) for key, arg in native_arguments(doc, node).items()}
    return ActivityTemplate(local(node.tag),package.source_sha256,member,path,
                            package.entries[member][node.start:node.end],node.start_end-node.start,dict(node.namespaces),
                            dict(node.attributes),types,node.attributes.get('Positioning'))


def _qualified_span(data, node, name):
    if name not in node.spans:
        raise EngineError(f'Missing existing property: {name}')
    return node.spans[name]


def qualify_fragment(source, opener_length, namespaces):
    """Copy lexical namespace bindings when a fragment changes context."""
    existing_declarations = {match.decode() for match in re.findall(
        br'\sxmlns(?::([A-Za-z_][\w.-]*))?\s*=', source[:opener_length])}
    declarations = b''.join(b' xmlns'+(b':'+p.encode() if p else b'')+b'="'+escape(u,True)+b'"'
                            for p,u in sorted(namespaces.items())
                            if p != 'xml' and p not in existing_declarations)
    opener = opener_length-1
    if source[:opener].rstrip().endswith(b'/'):
        opener = source.rfind(b'/',0,opener)
    if opener < 0:
        raise EngineError('Invalid template fragment')
    return source[:opener]+declarations+source[opener:]


def _render(template, package, properties, arguments, identifiers):
    if not isinstance(properties,dict) or any(not isinstance(k,str) or not isinstance(v,str) for k,v in properties.items()):
        raise EngineError('Properties must be string pairs')
    source = template.xml
    # Namespace declarations are copied from the source lexical scope, not
    # invented; the fragment can then be parsed independently.
    source = qualify_fragment(source, template.start_tag_length, template.namespaces)
    doc = XmlDocument(source)
    node = doc.nodes[0]
    if node.tag != '{'+SAC+'}'+template.kind:
        raise EngineError('Template provenance/type mismatch')
    if any(k not in node.attributes for k in properties):
        raise EngineError('Only existing activity attributes may be set')
    for key in ('Positioning', 'CreationType', 'VariableType'):
        if key in properties and properties[key] != node.attributes.get(key):
            raise EngineError(f'Changing {key} requires a separate native template')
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
    if set(identifiers)-GEOMETRY.keys():
        raise EngineError('Unsupported explicit activity identifier')
    used = {n.attributes[key] for n in dest.nodes for key in GEOMETRY if key in n.attributes}
    for key,prefix in GEOMETRY.items():
        native_id = node.attributes.get(key, '')
        if native_id and not native_id.startswith('{'):
            family = re.fullmatch(r'([A-Za-z]+)[0-9]+', native_id)
            if family:
                prefix = family[1]
            if key in identifiers:
                changes[key] = requested_identifier(key, native_id, identifiers[key], used)
            else:
                number = max((int(v[len(prefix):]) for v in used
                              if re.fullmatch(re.escape(prefix)+r'\d+',v,re.I)), default=0)+1
                changes[key] = prefix+str(number)
            used.add(changes[key])
        elif key in identifiers:
            raise EngineError(f'Missing native identifier {key}')
    if node.attributes.get('AutoLink','').lower() == 'true' and 'AutoLinkGeometryName' not in changes:
        raise EngineError('AutoLink template lacks an allocatable link ID')
    changes.update(properties)
    edits = argument_edits(doc, node, arguments) + variable_binding_edits(doc, node, properties)
    for name,value in changes.items():
        a,b = _qualified_span(source,node,name)
        edits.append((a,b,escape(value,True)))
    for a,b,v in sorted(edits,reverse=True):
        source = source[:a]+v+source[b:]
    XmlDocument(source)
    return source,changes


def insert_activity(package, template, sequence_path, properties=None, *, arguments=None, identifiers=None):
    """Return replacement member bytes and provenance for one native clone."""
    member = _member(package)
    data = package.entries[member]
    doc = XmlDocument(data)
    parent = doc.by_path.get(sequence_path)
    if not doc.editable or parent is None or parent.tag != '{'+WF+'}Sequence' or parent.self_closing:
        raise EngineError('Insertion requires an explicit Sequence node')
    fragment,assigned = _render(template, package, properties or {}, arguments or {}, identifiers or {})
    # Insert immediately before the closing tag, preserving every existing byte.
    if data[parent.text_end:parent.end].startswith(b'</') is False:
        raise EngineError('Sequence closing tag unavailable')
    result = data[:parent.text_end]+fragment+data[parent.text_end:]
    XmlDocument(result)
    return {'member':member,'bytes':result,'assigned':assigned,
            'provenance':{'source_sha256':template.source_sha256,'member':template.member,
                          'path':template.path,'fragment_sha256':sha256(template.xml).hexdigest()}}
