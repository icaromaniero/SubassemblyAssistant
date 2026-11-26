"""Generate Sprint 03 structural experiments from pinned native PKTs."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))

from pkt_engine.flow_analysis import analyze_native_availability
from pkt_engine.flow_edit import (clone_subgraph, insert_flow_decision,
                                  insert_flow_step, insert_progressive_decisions)
from pkt_engine.flow_graph import read_graph
from pkt_engine.package import Package
from pkt_engine.validation import validate_package
from pkt_engine.xml_index import SAC, XmlDocument

BASE_HASH = '841b2d69d59a056ce31fba54893f6f3b9b2ad4adbc44e91cfaec8330d9b0773d'
CHART = '/0/3'
START = CHART+'/2/0'
DECISION = START+'/2/0'
STEP = DECISION+'/1/0'


def workflow(package):
    member, = (name for name in package.entries if name.lower().endswith('.xaml'))
    return member, package.entries[member]


def graph_action(data, display_name):
    doc = XmlDocument(data)
    return next(doc.by_path[n.parent] for n in doc.nodes
                if n.attributes.get('DisplayName') == display_name)


def step_properties(label):
    return {'DisplayName': label, 'FromPoint': 'P1'}


def check_progressive_paths(data, conditions, join):
    graph = read_graph(data, CHART)
    targets = {(edge.source, edge.label): edge.target for edge in graph.edges}
    current = targets[CHART, 'start']
    current = targets[current, 'next']
    for condition in conditions:
        if graph.nodes[current].attributes.get('Condition') != condition:
            raise RuntimeError(f'Unexpected decision order at {current}')
        arm = targets[current, 'true']
        while arm != join:
            arm = targets[arm, 'next']
        current = targets[current, 'false']
    while current != join:
        current = targets[current, 'next']


def save(base, member, candidate, output):
    base.repack(output, {member: candidate})
    saved = Package.read(output)
    if set(saved.entries) != set(base.entries) or [
            name for name in base.entries if saved.entries[name] != base.entries[name]] != [member]:
        raise RuntimeError('Expected one changed package member')
    graph = read_graph(saved.entries[member], CHART)
    validation = validate_package(saved)
    if graph.diagnostics or not validation['valid']:
        raise RuntimeError(graph.diagnostics or validation['diagnostics'])
    return {
        'file': output.name, 'sha256': saved.source_sha256,
        'nodes': len(graph.nodes), 'edges': len(graph.edges),
        'structural_validation': validation['structural_validation'],
        'package_diagnostics': sorted({d['code'] for d in validation['diagnostics']}),
        'availability_diagnostics': analyze_native_availability(saved.entries[member], CHART),
        'sac_opening': 'not_tested', 'civil3d_execution': 'not_tested',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--aux-link', type=Path, required=True,
                        help='SAC-native PKT with a CreateAuxLink activity')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()

    base = Package.read(args.base)
    if base.source_sha256 != BASE_HASH:
        parser.error('Unexpected base revision. See SPRINT03_DELIVERY_REPORT.md.')
    member, data = workflow(base)
    aux_base = Package.read(args.aux_link)
    aux_member, aux_data = workflow(aux_base)
    link = next(n for n in XmlDocument(aux_data).nodes if n.tag == '{'+SAC+'}CreateAuxLink')
    args.output.mkdir(parents=True, exist_ok=False)
    records = []

    edited = insert_flow_step(data, CHART, STEP, 'next', data, CHART, STEP,
                              properties={'DisplayName': 'Sprint 03A AP3'})
    records.append(save(base, member, edited, args.output/'03A_FlowStep.pkt'))

    edited = insert_flow_decision(data, CHART, START, 'next', data, CHART, DECISION, '[profil.IsValid]',
                                  STEP, STEP, true_properties={'DisplayName': 'Sprint 03B true'},
                                  false_properties={'DisplayName': 'Sprint 03B false'})
    records.append(save(base, member, edited, args.output/'03B_Piloto01_Decisao.pkt'))

    queries = [(condition, step_properties(label)) for condition, label in [
        ('[SA.IsLayout()]', 'Sprint 03C Layout'),
        ('[profil.IsValid]', 'Sprint 03C perfil'),
        ('[eg.IsValid]', 'Sprint 03C superfície'),
    ]]
    edited = insert_progressive_decisions(
        data, CHART, START, 'next', data, CHART, DECISION, STEP, queries,
        fallback_properties=step_properties('Sprint 03C fallback'))
    layout = graph_action(edited, 'Sprint 03C Layout')
    point = next(n for n in XmlDocument(edited).nodes
                 if n.parent == layout.path and 'PointNumber' in n.attributes)
    edited = insert_flow_step(
        edited, CHART, layout.path, 'next', data, CHART, STEP,
        properties={'DisplayName': 'Sprint 03C link', 'StartPoint': 'P1',
                    'EndPoint': point.attributes['PointNumber']},
        activity_exemplar=(aux_data, link.path))

    # Clone the point/link pair into the fallback entry and remap its internal endpoint.
    graph = read_graph(edited, CHART)
    layout = graph_action(edited, 'Sprint 03C Layout')
    link_step = graph_action(edited, 'Sprint 03C link')
    fallback = graph_action(edited, 'Sprint 03C fallback')
    join = next(e.target for e in graph.edges if e.source == link_step.path and e.label == 'next')
    edited = clone_subgraph(edited, CHART, fallback.path, 'next', edited, CHART, layout.path, join)
    graph = read_graph(edited, CHART)
    link_step = graph_action(edited, 'Sprint 03C link')
    join = next(e.target for e in graph.edges if e.source == link_step.path and e.label == 'next')
    check_progressive_paths(edited, [condition for condition, _ in queries], join)
    records.append(save(base, member, edited, args.output/'03C_Piloto02_Consultas.pkt'))

    manifest = {
        'base': {'file': args.base.name, 'sha256': base.source_sha256, 'member': member},
        'aux_link': {'file': args.aux_link.name, 'sha256': aux_base.source_sha256,
                     'member': aux_member, 'path': link.path},
        'outputs': records,
    }
    (args.output/'summary.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n',
                                           encoding='utf-8')


if __name__ == '__main__':
    main()
