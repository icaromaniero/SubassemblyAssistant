"""Generate reproducible evidence in a new directory; never alter input PKTs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from pkt_engine.package import Package
from pkt_engine.inventory import inspect_package, is_activity
from pkt_engine.validation import validate_package
from pkt_engine.comparison import compare_packages
from pkt_engine.xml_index import XmlDocument, XAML, local
from pkt_engine.editing import patch_package


def dump(path, value):
    with path.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,ensure_ascii=False,indent=2)
        stream.write('\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--check-originals',action='store_true')
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    manifest = json.loads((ROOT/'tests/fixtures/manifest.json').read_text(encoding='utf-8'))
    summaries, activities, sources = [],{},[]
    for item in manifest:
        fixture = ROOT/'tests/fixtures'/item['fixture']
        package = Package.read(fixture)
        if package.source_sha256 != item['sha256']:
            raise ValueError(f'Fixture hash differs: {fixture}')
        inv = inspect_package(package)
        validation = validate_package(package)
        stem = fixture.stem
        output = args.output/(stem+'.roundtrip.pkt')
        package.repack(output)
        compare = compare_packages(package,Package.read(output))
        dump(args.output/(stem+'.inspect.json'),inv)
        dump(args.output/(stem+'.validate.json'),validation)
        dump(args.output/(stem+'.compare.json'),compare)
        source_state = 'not_checked'
        if args.check_originals:
            source_state = 'unchanged' if sha256(Path(item['source']).read_bytes()).hexdigest()==item['sha256'] else 'CHANGED'
        summaries.append({'fixture':item['fixture'],'source_sha256':item['sha256'],
                          'counts':inv['counts'],'structural_validation':validation['structural_validation'],
                          'diagnostics':dict(Counter(d['code'] for d in validation['diagnostics'])),
                          'identical_internal_content':compare['identical_content'],
                          'fixture_unchanged':sha256(fixture.read_bytes()).hexdigest()==item['sha256'],
                          'original_state':source_state,'sac_opening':'not_tested','civil3d_execution':'not_tested'})
        sources.append({'fixture':item['fixture'],'sha256':item['sha256']})
        for member, data in package.entries.items():
            if not member.endswith('.xaml'):
                continue
            doc = XmlDocument(data)
            for n in doc.nodes:
                if not is_activity(n):
                    continue
                entry = activities.setdefault(n.tag,{'qname':n.tag,'name':local(n.tag),'occurrences':0,
                        'attributes':{},'property_elements':set(),'positioning_argument_sets':{},'examples':[],
                        'generation_support':'not_implemented','autodesk_test_status':'not_tested'})
                entry['occurrences'] += 1
                for key,value in n.attributes.items():
                    values = entry['attributes'].setdefault(key,{'occurrences':0,'observed_samples':[]})
                    values['occurrences'] += 1
                    if len(values['observed_samples'])<3 and value not in values['observed_samples']:
                        values['observed_samples'].append(value)
                keys = []
                for childpath in n.children:
                    child = doc.by_path[childpath]
                    if '.' in local(child.tag):
                        entry['property_elements'].add(child.tag)
                    if local(child.tag).endswith('.Arguments'):
                        keys.extend(doc.by_path[p].attributes.get('{'+XAML+'}Key','') for p in child.children)
                if 'Positioning' in n.attributes:
                    mode = n.attributes['Positioning']
                    seen = entry['positioning_argument_sets'].setdefault(mode,[])
                    keyset = sorted(k for k in keys if k)
                    if keyset not in seen:
                        seen.append(keyset)
                if len(entry['examples'])<3:
                    entry['examples'].append({'fixture':item['fixture'],'sha256':item['sha256'],'member':member,
                                              'path':n.path,'namespaces':n.namespaces})
    for entry in activities.values():
        entry['property_elements'] = sorted(entry['property_elements'])
    dump(args.output/'SAC_ACTIVITY_CATALOG.json',{'schema_version':1,'scope':'observed in three real fixtures; not a complete SAC schema',
         'sources':sources,'activities':[activities[k] for k in sorted(activities)]})

    # Cosmetic edit: no engineering formulas or parameters are changed.
    original = Package.read(ROOT/'tests/fixtures/solo_atual.pkt')
    inv = inspect_package(original)
    point = next(n for n in inv['inventory']['points'] if n['type']=='CreatePoint')
    patch = {'member':point['member'],'path':point['path'],'attribute':'DisplayName',
             'expected':point['attributes']['DisplayName'],'value':point['attributes']['DisplayName']+' (Sprint01 TESTE)'}
    replacements = patch_package(original,[patch])
    output = args.output/'solo_atual.edit-demo.pkt'
    original.repack(output,replacements)
    edited = Package.read(output)
    comparison = compare_packages(original,edited)
    validation = validate_package(edited)
    change = comparison['changed']
    exact = (len(change)==1 and len(change[0]['xml_changes'])==1
             and change[0]['xml_changes'][0]['field']=='attributes.DisplayName')
    dump(args.output/'edit-demo.patch.json',[patch])
    dump(args.output/'edit-demo.compare.json',comparison)
    dump(args.output/'edit-demo.validate.json',validation)
    summary = {'python':platform.python_version(),'platform':platform.platform(),'packages':summaries,
               'edit_demo':{'only_requested_value_changed':exact,'structural_validation':validation['structural_validation'],
                            'sac_opening':'not_tested','civil3d_execution':'not_tested'}}
    dump(args.output/'summary.json',summary)
    ok = exact and validation['valid'] and all(s['identical_internal_content'] and s['fixture_unchanged']
         and s['structural_validation']!='failed' and s['original_state']!='CHANGED' for s in summaries)
    print(json.dumps({'output':str(args.output),'passed':ok,'packages':len(summaries),'catalog_activities':len(activities)}))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
