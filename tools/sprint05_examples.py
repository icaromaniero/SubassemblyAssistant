"""Generate generic native compiler exercises, with 3 then 30 candidates."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

from pkt_engine.compiler import generate_specification

BASE_SHA = '841b2d69d59a056ce31fba54893f6f3b9b2ad4adbc44e91cfaec8330d9b0773d'
MODELS_SHA = '1480622f2a39a1fb07c83338bd475ab2f65fb9ebae37ba19462ba6b0a04a910c'
CHART = '/0/3'
SOURCE = CHART+'/2/0'
DECISION = SOURCE+'/2/0'
STEP = DECISION+'/1/0'
POINT = STEP+'/2/0/1'
SEQUENCE = STEP+'/2/0/2/0/2/0/2/0/2/0/1'
TRATIVOD = '/0/3/2/0/2/0/1/1/0'
AL_LINK = TRATIVOD+'/2/0'*10+'/1/1'
INTERSECTION = TRATIVOD+'/2/0'*11+'/1/2'
SURFACE = TRATIVOD+'/2/0'*3+'/1'


def activity(template, label, *, point=None, link=None, properties=None, arguments=None):
    ids = {key: val for key, val in [('PointNumber', point), ('LinkNumber', link)] if val is not None}
    return {'template': template, 'properties': {'DisplayName': label, **(properties or {})},
            'arguments': arguments or {}, 'identifiers': ids}


def specification(base, models, count):
    edge = {'chart': CHART, 'source': SOURCE, 'edge': 'next',
            'models': {'package': 'base', 'chart': CHART, 'step': STEP, 'decision': DECISION}}
    prepare = [
        activity('point', 'Limite inferior do ensaio', point='AP601',
                 properties={'FromPoint': 'P1'}, arguments={'DeltaY1': '-30'}),
        activity('point', 'Limite superior do ensaio', point='AP602',
                 properties={'FromPoint': 'P1'}, arguments={'DeltaY1': '30'}),
        activity('link', 'Segmento vertical do ensaio', link='AL601',
                 properties={'StartPoint': 'AP601', 'EndPoint': 'AP602'}),
    ]
    query = activity('surface', 'Consulta {{i}}', point='AP1{{i}}',
                     properties={'FromPoint':'P1', 'ShowErrors':'False'},
                     arguments={'DeltaX4': '[DeslocamentoEnsaio * {{i}}]', 'SurfaceTarget4': '[SoloEnsaio]'})
    intersection = activity('intersection', 'Interseção {{i}}', point='AP2{{i}}',
                            properties={'ShowErrors':'False'},
                            arguments={'IntersectionLinkPointSlope_FirstLink':'AL601',
                                       'IntersectionLinkPointSlope_Point':'AP1{{i}}',
                                       'IntersectionLinkPointSlope_ExtendFirstLink':'False'})
    candidate = {'condition': '[AP1{{i}}.IsValid AndAlso AP2{{i}}.IsValid]',
                 'prepare': [query, intersection],
                 'success': activity('point', 'Primeiro resultado {{i}}', point='AP3{{i}}',
                                     properties={'FromPoint':'AP2{{i}}'})}
    return {
        'schema_version': 1, 'base': {'path': base, 'sha256': BASE_SHA},
        'sources': {'native': {'path': models, 'sha256': MODELS_SHA}},
        'templates': {'point': {'package':'base','path':POINT},
                      'link': {'package':'native','path':AL_LINK},
                      'surface': {'package':'native','path':SURFACE},
                      'intersection': {'package':'native','path':INTERSECTION},
                      'variable': {'package':'native','path':'/0/3/0/17'}},
        'dependencies': {'base': [], 'segment': ['base'], 'surface': ['base'],
                         'intersection': ['segment','surface'], 'choice': ['intersection']},
        'operations': [
            {'op':'declare','kind':'parameter','name':'DeslocamentoEnsaio','like':'rozmer',
             'default':'2','display_name':'Deslocamento de ensaio'},
            {'op':'set_default','kind':'parameter','name':'DeslocamentoEnsaio','expected':'2','default':'2.5'},
            {'op':'declare','kind':'target','name':'SoloEnsaio','like':'eg',
             'default':'[new PreviewSurfaceTarget("SoloEnsaio", True, 1000, 1.5, -1000, 1.5)]',
             'display_name':'Superfície de ensaio'},
            {'op':'declare','kind':'variable','name':'CodigoEnsaio','scope':CHART,'template':'variable'},
            {'op':'activity','sequence':SEQUENCE,
             'activity':activity('point', 'Exercício da Activity Factory', point='AP610',
                                 properties={'FromPoint':'P1'}, arguments={'DeltaY1':'1'})},
            {'op':'first_valid', **edge, 'prepare':prepare,
             'candidates':[{'repeat_candidates':{'index':'i','count':count,'body':candidate}}],
             'fallback':activity('point', 'Fallback de ensaio', point='AP600',
                                 properties={'FromPoint':'P1'}, arguments={'DeltaY1':'-1'})},
            {'op':'layout','chart':CHART}
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--models', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    base = os.path.relpath(args.base.resolve(), args.output.resolve())
    models = os.path.relpath(args.models.resolve(), args.output.resolve())
    for count in (3,30):
        name = f'Ensaio_Parametrico_{count:02}'
        spec = specification(base, models, count)
        (args.output/f'{name}.json').write_text(json.dumps(spec, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')
        report = generate_specification(spec, args.output, args.output/f'{name}.pkt')
        (args.output/f'{name}.report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
