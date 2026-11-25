"""Generate local, untracked native-clone PKTs for SAC 2026 homologation."""
import json
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from pkt_engine.package import Package
from pkt_engine.xml_index import XmlDocument,local
from pkt_engine.activity_factory import extract_template,insert_activity,SUPPORTED
from pkt_engine.validation import validate_package


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=ROOT/'artifacts/sprint02')
    output=parser.parse_args().output
    output.mkdir(parents=True,exist_ok=False)
    sources=[ROOT/'tests/fixtures/solo_atual.pkt',ROOT/'tests/fixtures/barragem.pkt']
    records=[]
    for path in sources:
        package=Package.read(path)
        member=next(n for n in package.entries if n.endswith('.xaml'))
        document=XmlDocument(package.entries[member])
        sequence=next(n for n in document.nodes if local(n.tag)=='Sequence' and not n.self_closing)
        found=set()
        for node in document.nodes:
            kind=local(node.tag)
            if kind not in SUPPORTED or kind in found:
                continue
            found.add(kind)
            try:
                result=insert_activity(package,extract_template(package,node.path),sequence.path)
                candidate=output/(path.stem+'_'+kind+'.pkt')
                package.repack(candidate,{member:result['bytes']})
                report=validate_package(Package.read(candidate))
                records.append({'source':path.name,'activity':kind,'output':candidate.name,
                                'assigned':result['assigned'],'provenance':result['provenance'],
                                'structural_validation':report['structural_validation'],
                                'diagnostics':[d['code'] for d in report['diagnostics']],
                                'sac_opening':'not_tested','civil3d_execution':'not_tested'})
            except Exception as exc:
                records.append({'source':path.name,'activity':kind,'status':'unsupported',
                                'reason':str(exc)})
    (output/'summary.json').write_text(json.dumps(records,indent=2,ensure_ascii=False),encoding='utf-8')
    print(json.dumps({'generated':sum('output' in x for x in records),'unsupported':sum('output' not in x for x in records)}))


if __name__=='__main__': main()
