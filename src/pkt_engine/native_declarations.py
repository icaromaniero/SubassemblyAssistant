"""Lexical declaration and default editing for explicitly observed formats."""
import re
from math import isfinite

from .editing import escape
from .errors import EngineError
from .flow_edit import _apply, _compatible, _render, _value
from .xml_index import WF, XAML, XmlDocument, local

X = '{'+XAML+'}'
TARGET = re.compile(r'InArgument\([^:()]+:(Surface|Elevation|Offset)Target\)')
SCALAR = re.compile(r'InArgument\(x:(String|Double|Int32|Boolean)\)')


def _one(values, label):
    if len(values) != 1:
        raise EngineError(f'Expected exactly one native {label}')
    return values[0]


def _document(data):
    doc = XmlDocument(data)
    if not doc.editable:
        raise EngineError('Declaration edits require UTF-8')
    return doc


def _attribute_clone(doc, owner, key, new_name, value):
    # Copy the observed qualified attribute name and quoting convention.
    begin, end = owner.spans[key]
    prefix = doc.buffer[owner.start:begin]
    match = re.search(br'([^\s=<>]+)(\s*=\s*)([\'"])$', prefix)
    if not match:
        raise EngineError(f'Cannot locate the lexical default attribute for {key}')
    qualified = match[1].decode()
    replacement = qualified.rsplit('.', 1)[0]+'.'+new_name
    return b' '+replacement.encode()+match[2]+match[3]+escape(value, True)+doc.buffer[end:end+1]


def _set_node_text(doc, node, value):
    if node.self_closing or node.children:
        raise EngineError(f'Expected editable scalar parameter text on {node.path}')
    return _value(doc, node, value)


def _validate_default(scalar, value):
    if scalar == 'String':
        if value.startswith(('{', '[')):
            raise EngineError('Scalar string defaults require literal text')
        return
    patterns = {'Double': r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?',
                'Int32': r'[+-]?\d{1,10}', 'Boolean': r'(?:True|False|true|false)'}
    if not re.fullmatch(patterns[scalar], value):
        raise EngineError(f'Expected a literal {scalar} default')
    if scalar == 'Double' and not isfinite(float(value)):
        raise EngineError('Expected a finite Double default')
    if scalar == 'Int32' and not -(2**31) <= int(value) < 2**31:
        raise EngineError('Int32 default outside supported range')


def _variable(data, op, model):
    doc = _document(data)
    owner = doc.by_path.get(op['scope'])
    if owner is None or owner.tag not in ('{'+WF+'}Flowchart', '{'+WF+'}Sequence'):
        raise EngineError('Variable scope must be a native Flowchart or Sequence')
    container = _one([doc.by_path[p] for p in owner.children
                      if doc.by_path[p].tag == owner.tag+'.Variables'], 'Variables collection')
    variables = [doc.by_path[p] for p in container.children if doc.by_path[p].tag == '{'+WF+'}Variable']
    name = op['name']
    same = [n for n in variables if n.attributes.get('Name', '').casefold() == name.casefold()]
    if op['op'] == 'set_default':
        node = _one(same, f'variable {name}')
        if 'Default' not in node.spans or node.attributes['Default'] != op['expected']:
            raise EngineError(f'Variable {name} lacks the expected native Default attribute')
        return _apply(data, [_value(doc, node, op['default'], 'Default')])
    if same:
        raise EngineError(f'Variable already exists in scope: {name}')
    source, node = model
    if node.tag != '{'+WF+'}Variable' or 'Name' not in node.spans or node.children or container.self_closing:
        raise EngineError('Expected native scalar Variable with a Name and explicit destination collection')
    _compatible(node, container)
    changes = [_value(source, node, name, 'Name')]
    if 'default' in op:
        if 'Default' not in node.spans:
            raise EngineError('Variable model requires an observed Default attribute')
        changes.append(_value(source, node, op['default'], 'Default'))
    elif 'Default' in node.spans:
        raise EngineError('A default value is required when cloning a model with Default')
    return _apply(data, [(container.text_end, container.text_end, _render(source, node, changes))])


def apply_declaration(entries, member, op, variable_model=None):
    """Return replacement bytes, synchronizing observed scalar ATC mirrors."""
    if op['kind'] == 'variable':
        return {member: _variable(entries[member], op, variable_model)}

    doc = _document(entries[member])
    root = doc.nodes[0]
    members = _one([doc.by_path[p] for p in root.children if doc.by_path[p].tag == X+'Members'], 'x:Members')
    properties = [doc.by_path[p] for p in members.children if doc.by_path[p].tag == X+'Property']
    declare = op['op'] == 'declare'
    name = op['name']
    old_name = op['like'] if declare else name
    node = _one([n for n in properties if n.attributes.get('Name') == old_name], f'x:Property {old_name}')
    if declare and any(n.attributes.get('Name', '').casefold() == name.casefold() for n in properties):
        raise EngineError(f'Input symbol already exists: {name}')
    expression_type = node.attributes.get('Type', '')
    target = TARGET.fullmatch(expression_type) if op['kind'] == 'target' else None
    scalar = SCALAR.fullmatch(expression_type) if op['kind'] == 'parameter' else None
    if not (target or scalar):
        raise EngineError(f'Unsupported native {op["kind"]} type: {expression_type}')
    defaults = [key for key in root.spans if local(key) == 'Subassembly.'+old_name]
    key = _one(defaults, f'Subassembly.{old_name} default attribute')
    old_default = root.attributes[key]
    new_default = op['default']
    if not declare and op['expected'] != old_default:
        raise EngineError(f'Default precondition failed for {old_name}')
    if scalar:
        _validate_default(scalar[1], new_default)
    else:
        constructor = 'Preview'+target[1]+'Target'
        def preview(value, symbol):
            return re.fullmatch(r'\[new '+constructor+r'\("'+re.escape(symbol)+r'",.+\)\]', value)
        if not preview(old_default, old_name) or not preview(new_default, name):
            raise EngineError(f'Expected observed {constructor} bound to the target name')

    patches = []
    if declare:
        name_edit = _value(doc, node, name, 'Name')
        prop_edits = [name_edit]
        if label := op.get('display_name'):
            field = _one([n for n in doc.nodes if n.path.startswith(node.path+'/')
                          and local(n.tag) == 'DisplayName2Attribute' and 'DisplayName' in n.spans],
                         'DisplayName2Attribute')
            prop_edits.append(_value(doc, field, label, 'DisplayName'))
        attr_end = root.spans[key][1]+1
        patches.extend([(attr_end, attr_end, _attribute_clone(doc, root, key, name, new_default)),
                        (members.text_end, members.text_end, _render(doc, node, prop_edits))])
    else:
        patches.append(_value(doc, root, new_default, key))

    replacements = {member: _apply(entries[member], patches)}
    atc_matches = []
    for filename, data in entries.items():
        suffix = filename.lower().rsplit('.', 1)[-1]
        if suffix not in ('atc', 'pvd', 'emd', 'cdmd'):
            continue
        other = _document(data)
        for item in other.nodes:
            used = any(value.casefold() == old_name.casefold() for value in item.attributes.values())
            mirrors = local(item.tag).casefold() == old_name.casefold()
            if suffix == 'atc' and mirrors and item.parent and local(other.by_path[item.parent].tag) == 'Params':
                atc_matches.append((filename, other, item))
            elif used or mirrors or item.text.strip().casefold() == old_name.casefold():
                raise EngineError(f'Unsupported mirror of {old_name} in {filename} at {item.path}')
    if target:
        if atc_matches:
            raise EngineError(f'Unsupported ATC mirror for target {old_name}')
        return replacements

    filename, atc, mirror = _one(atc_matches, f'ATC Params/{old_name} scalar mirror')
    if mirror.tag != old_name or 'DataType' not in mirror.attributes or mirror.text.strip() != old_default.strip():
        raise EngineError(f'Unsynchronized or unsupported ATC default for {old_name}')
    change = _set_node_text(atc, mirror, new_default)
    if declare:
        parent = atc.by_path[mirror.parent]
        if any(local(atc.by_path[p].tag).casefold() == name.casefold() for p in parent.children):
            raise EngineError(f'ATC parameter already exists: {name}')
        mirror_edits = [change]
        if 'Description' in mirror.spans and mirror.attributes['Description'] == old_name:
            mirror_edits.append(_value(atc, mirror, name, 'Description'))
        if 'display_name' in op:
            if 'DisplayName' not in mirror.spans:
                raise EngineError('Missing ATC parameter DisplayName')
            mirror_edits.append(_value(atc, mirror, op['display_name'], 'DisplayName'))
        clone = _render(atc, mirror, mirror_edits)
        clone = re.sub(br'^<'+old_name.encode()+br'\b', b'<'+name.encode(), clone, count=1)
        clone = re.sub(br'</'+old_name.encode()+br'>$', b'</'+name.encode()+b'>', clone)
        change = (parent.text_end, parent.text_end, clone)
    replacements[filename] = _apply(atc.buffer, [change])
    return replacements
