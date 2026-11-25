"""Optimistic, transactional edits to existing attribute/leaf-text values."""
from .errors import EngineError
from .xml_index import XmlDocument, XAML, local

IDENTITY_PROPERTIES = {'ActivityId','Name','PointNumber','LinkNumber','ShapeNumber',
                       'AutoLinkGeometryName','StartPointName','EndPointName'}


def escape(value, attribute=False):
    value = value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    value = value.replace('\r', '&#13;')
    if attribute:
        value = value.replace('"', '&quot;').replace("'", '&apos;').replace('\n', '&#10;').replace('\t', '&#9;')
    return value.encode('utf-8')


def patch_xml(data, patches):
    if not isinstance(patches, list):
        raise EngineError('Patches must be a list')
    doc = XmlDocument(data)
    if patches and not doc.editable:
        raise EngineError('Editing requires UTF-8 XML; original encoding will not be rewritten')
    edits, seen = [], set()
    for patch in patches:
        if not isinstance(patch, dict) or set(patch) - {'path','attribute','text','expected','value'}:
            raise EngineError('Invalid patch fields')
        if not all(k in patch for k in ('path','expected','value')) or not all(
                isinstance(patch[k], str) for k in ('path','expected','value')):
            raise EngineError('Patch requires string path, expected and value')
        attr = patch.get('attribute')
        text = patch.get('text') is True
        if (('attribute' in patch) == ('text' in patch)
                or ('attribute' in patch and not isinstance(attr,str))
                or ('text' in patch and not text)):
            raise EngineError('Choose exactly one attribute or text=true')
        node = doc.by_path.get(patch['path'])
        if node is None:
            raise EngineError(f'Node does not exist: {patch["path"]}')
        key = (node.path, attr)
        if key in seen:
            raise EngineError('Duplicate/overlapping patch')
        seen.add(key)
        if attr is not None:
            if attr not in node.attributes:
                raise EngineError(f'Existing attribute required: {attr}')
            if attr.startswith('{' + XAML + '}') or local(attr) in IDENTITY_PROPERTIES:
                raise EngineError('Identity/type changes are outside controlled property editing')
            old = node.attributes[attr]
            begin, end = node.spans[attr]
        else:
            if local(node.tag).rsplit('.',1)[-1] in IDENTITY_PROPERTIES:
                raise EngineError('Identity property-element edits are prohibited')
            if node.children or node.self_closing or b'<' in data[node.start_end:node.text_end]:
                raise EngineError('Text edit requires a plain, non-empty-element leaf')
            if node.tag == '{' + XAML + '}Reference':
                raise EngineError('Reference edits are outside controlled property editing')
            old = node.text
            begin, end = node.start_end, node.text_end
        if old != patch['expected']:
            raise EngineError(f'Patch precondition failed: {node.path}')
        if old != patch['value']:
            edits.append((begin, end, escape(patch['value'], attr is not None)))
    result = data
    for begin, end, replacement in sorted(edits, reverse=True):
        result = result[:begin] + replacement + result[end:]
    checked = XmlDocument(result)
    for patch in patches:
        node = checked.by_path[patch['path']]
        actual = node.attributes[patch['attribute']] if 'attribute' in patch else node.text
        if actual != patch['value']:
            raise EngineError('Patch postcondition failed: decoded value differs')
    return result


def patch_package(package, patches):
    if not isinstance(patches, list):
        raise EngineError('Patch plan must be a JSON list')
    grouped = {}
    for patch in patches:
        if not isinstance(patch, dict) or not isinstance(patch.get('member'), str):
            raise EngineError('Each patch requires member')
        member = patch['member']
        if member not in package.entries:
            raise EngineError(f'Member not found: {member}')
        grouped.setdefault(member, []).append({k: v for k, v in patch.items() if k != 'member'})
    return {member: patch_xml(package.entries[member], changes) for member, changes in grouped.items()}
