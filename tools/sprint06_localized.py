"""Generate deterministic pt-BR versions of the two Sprint 05 native exercises."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

from pkt_engine.compiler import generate_specification
from pkt_engine.package import Package
from pkt_engine.specification import load_specification
from pkt_engine.validation import validate_package
from pkt_engine.xml_index import XmlDocument
from pkt_engine.flow_edit import _apply

PT = {
    'inputs': {
        'Side': {'description':'Lado da seção'},
        'rozmer': {'display_name':'Módulo do muro','description':'Dimensão do módulo do muro'},
        'sklon': {'display_name':'Inclinação','description':'Inclinação do trecho'},
        'etyp': {'display_name':'Tipo de cálculo','description':'Método de cálculo'},
        'sKod': {'display_name':'Códigos de link','description':'Códigos de link'},
        'bKod1': {'display_name':'Código do ponto superior','description':'Código do ponto superior'},
        'eg': {'display_name':'Terreno'},
        'profil': {'display_name':'Perfil de controle do muro'},
        'oVyska': {'display_name':'Altura do muro'},
        'oVerze': {'display_name':'Versão'},
        'DeslocamentoEnsaio': {'description':'Afastamento horizontal de ensaio'},
    },
    'activities': {'1':'P1 · Ponto inicial'},
    'enums': [
        {'parameter':'etyp','option':'c','group':'typ','label':'Sempre acima do terreno'},
        {'parameter':'etyp','option':'f','group':'typ','label':'Permitir talude'},
    ],
}
EN = {
    'inputs': {'rozmer':{'display_name':'Wall module','description':'Wall module size'},
               'eg':{'display_name':'Ground surface'}, 'SoloEnsaio':{'display_name':'Test surface'}},
    'activities': {'1':'P1 · Start point'},
    'enums': [{'parameter':'etyp','option':'c','group':'typ','label':'Always above ground'}],
}


def prove_localization(before, after, changes):
    if before.entries.keys() != after.entries.keys():
        raise ValueError('Package membership changed during localization')
    for member, initial in before.entries.items():
        final = after.entries[member]
        edits = [item for item in changes if item['member'] == member]
        if not edits:
            if final != initial:
                raise ValueError(f'Unlisted member change in {member}')
            continue
        before_doc, after_doc = XmlDocument(initial), XmlDocument(final)
        spans = []
        for edit in edits:
            a, b = before_doc.by_path[edit['path']].spans[edit['attribute']]
            start, end = after_doc.by_path[edit['path']].spans[edit['attribute']]
            spans.append((start,end,initial[a:b]))
        if _apply(final, spans) != initial:
            raise ValueError(f'Nontranslated bytes changed in {member}')
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',type=Path,default=ROOT/'artifacts/sprint05_delivery')
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    names = [f'Ensaio_Parametrico_{count:02}_pt-BR{suffix}'
             for count in (3,30) for suffix in ('.json','.pkt','.report.json')]
    if any((args.output/name).exists() for name in (*names,'localization.json')):
        parser.error('Localization outputs already exist')
    records = []
    for count in (3,30):
        stem = f'Ensaio_Parametrico_{count:02}'
        spec = load_specification(args.previous/f'{stem}.json')
        before = Package.read(args.previous/f'{stem}.pkt')
        # Resolve pinned model paths relative to the destination specification.
        for pin in (spec['base'], *spec.get('sources',{}).values()):
            pin['path'] = os.path.relpath((args.previous/pin['path']).resolve(),args.output.resolve())
        spec['language'] = 'pt-BR'
        spec['translations'] = {'pt-BR':PT,'en-US':EN}
        name = f'{stem}_pt-BR'
        (args.output/f'{name}.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        output = args.output/f'{name}.pkt'
        compilation = generate_specification(spec,args.output,output)
        after = Package.read(output)
        evidence = prove_localization(before,after,compilation['localization']['changes'])
        report = validate_package(after,deep=True)
        if not report['valid']:
            raise ValueError(f'Deep validation failed on {name}: {report["diagnostics"]}')
        report['baseline_sha256'] = before.source_sha256
        report['language'] = compilation['language']
        report['specification_file_sha256'] = sha256((args.output/f'{name}.json').read_bytes()).hexdigest()
        report['localization'] = compilation['localization']
        report['compilation'] = compilation
        report['nontranslated_bytes_preserved'] = evidence
        (args.output/f'{name}.report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        records.append({'file':output.name,'sha256':after.source_sha256,'baseline_sha256':before.source_sha256,
                        'changes':len(compilation['localization']['changes']),'nontranslated_bytes_preserved':evidence,
                        'structural_validation':report['structural_validation']})
    (args.output/'localization.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__ == '__main__':
    main()
