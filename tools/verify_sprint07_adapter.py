"""Verify a clean, installed adapter against authorized local Sprint 05 fixtures."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from sprint05_examples import CHART, specification
from sprint06_localized import PT

from pkt_engine.flow_graph import read_graph
from pkt_engine.package import Package
from pkt_engine.xml_index import XmlDocument

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('adapter', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    model_dir = ROOT / 'tests/fixtures/sprint05_models'
    base, auxiliary = (model_dir / name for name in ('SkladbaZdi.pkt', 'Trativod.pkt'))
    digest = sha256(base.read_bytes()).hexdigest()
    spec = specification(str(base), str(auxiliary), 3)
    valid = out / 'specification.json'
    valid.write_text(json.dumps(spec), encoding='utf-8')
    invalid = out / 'invalid.json'
    bad_spec = deepcopy(spec)
    bad_spec['schema_version'] = 99
    invalid.write_text(json.dumps(bad_spec), encoding='utf-8')
    translations = out / 'translations.json'
    translations.write_text(json.dumps({'pt-BR': PT}), encoding='utf-8')
    generated, arranged, localized = (str(out / f'{name}.pkt') for name in ('generated', 'organized', 'localized'))
    records = {}

    def run(label, operation, expected=0, **fields):
        request = out / f'{label}.request.json'
        request.write_text(json.dumps({'operation': operation, **fields}), encoding='utf-8')
        proc = subprocess.run([str(args.adapter.resolve()), '--workspace', str(ROOT), str(request)],
                              cwd=out, capture_output=True, text=True, check=False)
        report = json.loads(proc.stdout)
        (out / f'{label}.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        assert proc.returncode == report['exit_code'] == expected, report
        assert report['engine_version'] == '0.7.0'
        records[label] = expected
        return report.get('result', report.get('error'))

    run('inspect', 'inspect_pkt', input=str(base), summary=True)
    run('valid', 'validate_spec', input=str(valid), check_sources=True)
    generation = run('generate', 'generate_pkt', input=str(valid), output=generated)
    assert any(row['operation']['op'] == 'set_default' for row in generation['operations'])
    layout = run('organize', 'organize_flowchart', input=generated, output=arranged, chart=CHART)
    assert not layout['layout']['after']
    report = run('localize', 'localize_pkt', input=arranged, output=localized, translations=str(translations))
    assert report['localization']['language'] == 'pt-BR'
    assert report['localization']['changes']
    assert report['localization']['nontranslated_bytes_preserved']
    assert run('validate', 'validate_pkt', input=localized)['valid']
    package = Package.read(localized)
    xaml, = [data for name, data in package.entries.items() if name.endswith('.xaml')]
    atc, = [data for name, data in package.entries.items() if name.endswith('.atc')]
    assert b'Subassembly.DeslocamentoEnsaio="2.5"' in xaml
    assert b'>2.5</DeslocamentoEnsaio>' in atc
    graph = read_graph(xaml, CHART)
    assert not graph.diagnostics
    decisions = {node.path for node in graph.nodes.values()
                 if 'AP1' in node.attributes.get('Condition', '') and 'IsValid' in node.attributes['Condition']}
    fallback, = [node for node in XmlDocument(xaml).nodes
                 if node.attributes.get('DisplayName') == 'Fallback de ensaio']
    assert len(decisions) >= 3
    assert any(edge.label == 'false' and edge.source in decisions
               and fallback.path.startswith(edge.target+'/') for edge in graph.edges)
    run('compare', 'compare_pkt', 1, input=str(base), other=localized)
    run('catalog', 'get_activity_catalog')
    bad_output = out / 'invalid.pkt'
    run('reject_spec', 'generate_pkt', 2, input=str(invalid), output=str(bad_output))
    assert not bad_output.exists()
    run('reject_overwrite', 'generate_pkt', 2, input=str(valid), output=str(base))
    run('reject_escape', 'inspect_pkt', 2, input='/etc/passwd')
    assert sha256(base.read_bytes()).hexdigest() == digest
    print(json.dumps({'operations': records, 'original_sha256': digest,
                      'localized_sha256': sha256(Path(localized).read_bytes()).hexdigest()}, indent=2))


if __name__ == '__main__':
    main()
