from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from pkt_engine.package import Package
from pkt_engine.inventory import inspect_package
from pkt_engine.validation import validate_package
from pkt_engine.comparison import compare_packages

X = 'http://schemas.microsoft.com/winfx/2006/xaml'
W = 'http://schemas.microsoft.com/netfx/2009/xaml/activities'
A = 'clr-namespace:Autodesk.SubassemblyComposer.ActivityLibrary;assembly=Subassembly.ActivityLibrary'


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.counter = 0

    def pkg(self, body, extra=None):
        self.counter += 1
        p = self.root / f'{self.counter}.pkt'
        xml = f'<Activity xmlns="{W}" xmlns:x="{X}" xmlns:a="{A}">{body}</Activity>'.encode()
        with ZipFile(p, 'w') as z:
            z.writestr('main.xaml', xml)
            for n, b in (extra or {}).items():
                z.writestr(n, b)
        return Package.read(p)

    def codes(self, p):
        return {d['code'] for d in validate_package(p)['diagnostics']}

    def test_references_forward_missing_and_duplicate_identity(self):
        good = self.pkg('<Flowchart><Flowchart.StartNode><x:Reference>id</x:Reference></Flowchart.StartNode><FlowStep x:Name="id"/></Flowchart>')
        self.assertTrue(validate_package(good)['valid'])
        self.assertIn('XAML_REFERENCE_MISSING', self.codes(self.pkg('<x:Reference>absent</x:Reference>')))
        self.assertIn('XAML_NAME_DUPLICATE', self.codes(self.pkg('<FlowStep x:Name="id"/><FlowStep x:Name="id"/>')))
        self.assertIn('FLOW_REFERENCE_TYPE', self.codes(self.pkg('<Flowchart><Flowchart.StartNode><x:Reference>id</x:Reference></Flowchart.StartNode><Sequence x:Name="id"/></Flowchart>')))

    def test_markup_reference_uses_namespace_uri(self):
        bad = self.pkg('<FlowStep Next="{x:Reference Missing}"/>')
        self.assertIn('XAML_REFERENCE_MISSING', self.codes(bad))

    def test_if_activity_reference_is_not_a_flow_edge(self):
        p = self.pkg('<If True="{x:Reference branch}"/><Sequence x:Name="branch"/>')
        self.assertNotIn('FLOW_REFERENCE_TYPE',self.codes(p))

    def test_type_argument_prefix_and_ignorable_prefix_must_exist(self):
        bad = self.pkg('<Variable x:TypeArguments="missing:Double" Name="v"/>')
        self.assertIn('NAMESPACE_PREFIX_MISSING', self.codes(bad))

    def test_namespace_value_binding_change_is_not_semantically_equal(self):
        a = self.pkg('<Variable xmlns:t="urn:one" x:TypeArguments="t:Value" Name="v"/>')
        b = self.pkg('<Variable xmlns:t="urn:two" x:TypeArguments="t:Value" Name="v"/>')
        changed = compare_packages(a,b)['changed'][0]
        self.assertFalse(changed['xml_semantically_equal'])

    def test_variable_scopes_not_global_duplicates(self):
        body = '<Sequence><Sequence.Variables><Variable Name="v"/></Sequence.Variables></Sequence>'
        self.assertNotIn('VARIABLE_DUPLICATE', self.codes(self.pkg(body + body)))
        self.assertIn('VARIABLE_DUPLICATE', self.codes(self.pkg('<Sequence><Sequence.Variables><Variable Name="v"/><Variable Name="v"/></Sequence.Variables></Sequence>')))

    def test_geometry_references_autolinks_and_conditional_duplicates(self):
        p = self.pkg('<a:CreatePoint PointNumber="P1"/><a:CreatePoint PointNumber="P2" FromPoint="P1" AutoLink="True" AutoLinkGeometryName="L1"/><a:CreateShape ShapeNumber="S1" Links="L1"/>')
        inv = inspect_package(p)['inventory']
        self.assertEqual(len(inv['points']), 2)
        self.assertEqual(inv['links'][0]['kind'], 'autolink')
        self.assertNotIn('GEOMETRY_REFERENCE_MISSING', self.codes(p))
        self.assertIn('GEOMETRY_REFERENCE_MISSING', self.codes(self.pkg('<a:CreatePoint PointNumber="P1" FromPoint="P404"/>')))
        duplicate = validate_package(self.pkg('<a:CreatePoint PointNumber="P1"/><a:CreatePoint PointNumber="P1"/>'))
        self.assertTrue(duplicate['valid'])
        self.assertIn('GEOMETRY_ID_REUSED', {d['code'] for d in duplicate['diagnostics']})

    def test_bad_metadata_member_and_bad_xml(self):
        self.assertIn('PACKAGE_REFERENCE_MISSING', self.codes(self.pkg('', {'a.atc': b'<DotNetClass Assembly="missing.xaml"/>'})))
        self.assertIn('XML_INVALID', self.codes(self.pkg('', {'a.emd': b'<Broken>'})))

    def test_strip_surface_outputs_and_geometry_isvalid_are_declarations(self):
        p = self.pkg('<a:StripSurfaceActivity StartPointName="P872" EndPointName="P873" LinkNumber="L871"/><a:CreateLink StartPoint="P872" EndPoint="P873" LinkNumber="L2"/><FlowDecision Condition="[P872.IsValid]"/>')
        self.assertNotIn('GEOMETRY_REFERENCE_MISSING',self.codes(p))
        self.assertNotIn('ISVALID_SYMBOL_UNDECLARED',self.codes(p))
        self.assertEqual(len(inspect_package(p)['inventory']['points']),2)

    def test_isvalid_warning_ignores_quoted_text_but_finds_missing_symbol(self):
        quoted = self.pkg('<FlowDecision Condition="[&quot;Missing.IsValid&quot; = &quot;text&quot;]"/>')
        self.assertNotIn('ISVALID_SYMBOL_UNDECLARED',self.codes(quoted))
        self.assertIn('ISVALID_SYMBOL_UNDECLARED',self.codes(self.pkg('<FlowDecision Condition="[Missing.IsValid]"/>')))

    def test_real_inventory_and_validation_statuses(self):
        p = Package.read(Path(__file__).parent / 'fixtures/solo_atual.pkt')
        inv = inspect_package(p)['inventory']
        self.assertEqual(len(inv['flowcharts']), 1)
        self.assertEqual(sum(n['type'] == 'CreatePoint' for n in inv['points']), 138)
        self.assertEqual(sum(n['type'] == 'AuxIntersection' for n in inv['points']), 30)
        self.assertEqual(len(inv['targets']), 3)
        self.assertTrue(inv['visual_metadata'])
        report = validate_package(p)
        self.assertEqual(report['sac_opening'], 'not_tested')
        self.assertEqual(report['civil3d_execution'], 'not_tested')

    def test_compare_bytes_semantics_changes_and_added_members(self):
        a = self.pkg('<FlowStep DisplayName="one"/>')
        b = self.pkg('<FlowStep DisplayName="two"/>', {'asset': b'new'})
        diff = compare_packages(a,b)
        self.assertFalse(diff['identical_content'])
        self.assertEqual(diff['added'], ['asset'])
        self.assertEqual(diff['changed'][0]['xml_changes'][0]['field'], 'attributes.DisplayName')
        self.assertTrue(compare_packages(a,a)['identical_content'])
        c = self.pkg("<FlowStep DisplayName='one'/>")
        self.assertTrue(compare_packages(a,c)['changed'][0]['xml_semantically_equal'])
