"""Deterministic member and structural XML differences (no workflow execution)."""
from hashlib import sha256
from pathlib import PurePosixPath
from .errors import EngineError
from .xml_index import XmlDocument, XML_MEMBERS


def xml_diff(left, right):
    changes = []
    for path in sorted(left.keys() | right.keys()):
        if path not in left or path not in right:
            changes.append({'path':path,'field':'element','before':left.get(path),'after':right.get(path)})
            continue
        a,b = left[path],right[path]
        for key in sorted(a['attributes'].keys() | b['attributes'].keys()):
            if a['attributes'].get(key) != b['attributes'].get(key):
                changes.append({'path':path,'field':'attributes.'+key,'before':a['attributes'].get(key),'after':b['attributes'].get(key)})
        for field in ['tag','content','namespaces']:
            if a[field] != b[field]:
                changes.append({'path':path,'field':field,'before':a[field],'after':b[field]})
    return changes


def compare_packages(left, right):
    a,b = left.entries,right.entries
    added,removed = sorted(b.keys()-a.keys()),sorted(a.keys()-b.keys())
    changed,unchanged = [],[]
    for name in sorted(a.keys() & b.keys()):
        if a[name] == b[name]:
            unchanged.append(name)
            continue
        item = {'member':name,'before_sha256':sha256(a[name]).hexdigest(),'after_sha256':sha256(b[name]).hexdigest()}
        if PurePosixPath(name).suffix.lower() in XML_MEMBERS:
            try:
                changes = xml_diff(XmlDocument(a[name]).semantic(),XmlDocument(b[name]).semantic())
                item.update(xml_semantically_equal=not changes,xml_changes=changes)
            except EngineError as exc:
                item['xml_error'] = str(exc)
        changed.append(item)
    return {'schema_version':1,'identical_content':not (added or removed or changed),
            'identical_archive':left.source_sha256==right.source_sha256,
            'left_sha256':left.source_sha256,'right_sha256':right.source_sha256,
            'added':added,'removed':removed,'changed':changed,'unchanged':unchanged,
            'xml_comparison':'QName, namespace bindings, attributes and ordered text/children; whitespace is significant; comments excluded'}
