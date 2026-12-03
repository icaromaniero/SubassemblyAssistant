from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pkt_engine.compiler import compile_specification, generate_specification
from pkt_engine.errors import EngineError
from pkt_engine.flow_graph import read_graph
from pkt_engine.flow_layout import inspect_layout
from pkt_engine.package import Package
from pkt_engine.xml_index import WF, XAML, XmlDocument, local
from tools.sprint05_examples import CHART, specification

MODELS = Path(__file__).resolve().parents[1]/'fixtures/sprint05_models'
BASE = MODELS/'SkladbaZdi.pkt'
AUX = MODELS/'Trativod.pkt'


@unittest.skipUnless(BASE.is_file() and AUX.is_file(), 'native Sprint 05 sample PKTs required')
class ParametricNativeTests(unittest.TestCase):
    def test_compiles_three_and_thirty_with_preparations_and_fallback(self):
        for count in (3, 30):
            with self.subTest(candidates=count), TemporaryDirectory() as temp:
                folder = Path(temp)
                spec = specification(str(BASE), str(AUX), count)
                first = generate_specification(spec, folder, folder/'generated.pkt')
                second = generate_specification(spec, folder, folder/'repeat.pkt')
                self.assertEqual(first['output_sha256'], second['output_sha256'])
                self.assertEqual(first['member_changes'], second['member_changes'])
                self.assertEqual(first['path_analysis'][0]['introduced'], [])
                generated = Package.read(folder/'generated.pkt')
                original = Package.read(BASE)
                self.assertEqual(set(generated.entries), set(original.entries))
                for name, value in original.entries.items():
                    if name not in first['member_changes']:
                        self.assertEqual(generated.entries[name], value)

                xaml = next(value for name,value in generated.entries.items() if name.endswith('.xaml'))
                atc = next(value for name,value in generated.entries.items() if name.endswith('.atc'))
                graph = read_graph(xaml, CHART)
                self.assertEqual(graph.diagnostics, [])
                self.assertEqual(inspect_layout(xaml, CHART).diagnostics, ())
                decisions = {node.attributes['Condition']: path for path,node in graph.nodes.items()
                             if node.tag == '{'+WF+'}FlowDecision'}
                doc = XmlDocument(xaml)
                edges = {(edge.source, edge.label): edge.target for edge in graph.edges}
                joins = set()
                for index in range(1, count+1):
                    condition = f'[AP1{index}.IsValid AndAlso AP2{index}.IsValid]'
                    current = decisions[condition]
                    yes = edges[current, 'true']
                    joins.add(edges[yes, 'next'])
                    no = edges[current, 'false']
                    if index < count:
                        self.assertTrue(any(doc.by_path[p].attributes.get('PointNumber') == f'AP1{index+1}'
                                            for p in graph.nodes[no].children))
                        self.assertEqual(edges[edges[no,'next'],'next'],
                                         decisions[f'[AP1{index+1}.IsValid AndAlso AP2{index+1}.IsValid]'])
                    else:
                        self.assertTrue(any(doc.by_path[p].attributes.get('DisplayName') == 'Fallback de ensaio'
                                            for p in graph.nodes[no].children))
                        joins.add(edges[no, 'next'])
                self.assertEqual(len(joins), 1)
                self.assertIn(b'Subassembly.DeslocamentoEnsaio="2.5"', xaml)
                self.assertIn(b'>2.5</DeslocamentoEnsaio>', atc)
                self.assertIn(b'Name="SoloEnsaio" Type="InArgument(asw:SurfaceTarget)"', xaml)
                self.assertIn(b'Name="CodigoEnsaio"', xaml)
                self.assertEqual(len(first['retained_compiled_members']), 1)

    def test_pinned_source_and_missing_flow_dependency_are_rejected(self):
        spec = specification(str(BASE), str(AUX), 3)
        spec['base']['sha256'] = '0'*64
        with self.assertRaisesRegex(EngineError, 'SHA-256 mismatch'):
            compile_specification(spec, MODELS)
        spec = specification(str(BASE), str(AUX), 3)
        candidate = spec['operations'][-2]['candidates'][0]['repeat_candidates']['body']
        candidate['condition'] = '[AP999.IsValid]'
        with self.assertRaisesRegex(EngineError, 'missing typed references'):
            compile_specification(spec, MODELS)

    def test_declared_target_and_workflow_variable_default_updates(self):
        spec = specification(str(BASE), str(AUX), 3)
        spec['operations'] = [
            {'op': 'set_default', 'kind':'target', 'name':'eg',
             'expected':'[new PreviewSurfaceTarget("eg", True, 1000, 1.239, -1000, 1.239)]',
             'default':'[new PreviewSurfaceTarget("eg", True, 1000, 2.5, -1000, 2.5)]'},
            {'op': 'set_default', 'kind':'variable', 'scope':CHART, 'name':'c',
             'expected':'[new EnumType(301, "c")]','default':'[new EnumType(301, "c", "etyp")]'},
        ]
        _, replacements, _ = compile_specification(spec, MODELS)
        self.assertEqual(len(replacements), 1)
        data, = replacements.values()
        doc = XmlDocument(data)
        self.assertTrue(any(n.attributes.get('Default') == '[new EnumType(301, "c", "etyp")]'
                            and local(n.tag) == 'Variable' for n in doc.nodes))

    @unittest.skipUnless((MODELS/'AnalyzaRozdiluVysek.pkt').is_file(), 'native String initializer model required')
    def test_string_initializer_synchronizes_native_out_argument(self):
        spec = specification(str(BASE), str(AUX), 3)
        spec['sources']['initializer'] = {
            'path': str(MODELS/'AnalyzaRozdiluVysek.pkt'),
            'sha256': '02031b4fdc4ca97d0c8f3ec1508815ff54bc212022bbeff53a77971dd4bf7338',
        }
        spec['templates']['initializer'] = {
            'package': 'initializer', 'path': '/0/3/2/0/2/0/2/0/1/1/0/2/0/2/0/2/0/1/0/2/0/1',
        }
        selection = spec['operations'][-2]
        spec['operations'] = [
            spec['operations'][3],
            {'op': 'step', **{key: selection[key] for key in ('chart','source','edge','models')},
             'activity': {'template':'initializer', 'properties': {'VariableName': 'CodigoEnsaio'},
                          'arguments': {'DefaultValue': '["P500"]'}}},
            spec['operations'][-1],
        ]
        _, replacements, report = compile_specification(spec, MODELS)
        xaml, = replacements.values()
        doc = XmlDocument(xaml)
        nodes = [n for n in doc.nodes if n.attributes.get('VariableName') == 'CodigoEnsaio']
        self.assertEqual(len(nodes), 1)
        name = nodes[0].path
        self.assertTrue(any(n.path.startswith(name+'/') and n.text == '[CodigoEnsaio]'
                            and local(n.tag) == 'OutArgument' for n in doc.nodes))
        self.assertTrue(any(n.path.startswith(name+'/') and n.text == '["P500"]'
                            and local(n.tag) == 'InArgument' for n in doc.nodes))
        self.assertEqual(report['path_analysis'][0]['introduced'], [])

    def test_native_localization_in_both_languages_preserves_other_bytes(self):
        from tools.sprint06_localized import EN, PT
        base_spec = specification(str(BASE), str(AUX), 3)
        original, before, baseline = compile_specification(base_spec, MODELS)
        self.assertEqual(baseline['language'], 'pt-BR')
        self.assertEqual(baseline['localization']['changes'], [])
        bilingual = {**base_spec, 'translations':{'pt-BR':PT, 'en-US':EN}}
        for language, label in [('pt-BR','Terreno'),('en-US','Ground surface')]:
            source, replacements, report = compile_specification({**bilingual,'language':language}, MODELS)
            self.assertEqual(report['language'], language)
            self.assertTrue(report['localization']['nontranslated_bytes_preserved'])
            self.assertEqual(report['path_analysis'], baseline['path_analysis'])
            self.assertEqual(report['retained_compiled_members'], baseline['retained_compiled_members'])
            member = next(n for n in replacements if n.endswith('.xaml'))
            self.assertIn(f'DisplayName="{label}"'.encode(), replacements[member])
            self.assertEqual(read_graph(before[member], CHART).edges, read_graph(replacements[member], CHART).edges)
            for name in replacements.keys()-before.keys():
                self.assertTrue(any(change['member'] == name for change in report['localization']['changes']))
