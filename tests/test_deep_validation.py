from types import SimpleNamespace
import unittest

from pkt_engine.deep_validation import expression_issue
from pkt_engine.validation import validate_package
from pkt_engine.xml_index import SAC, WF, XAML


class DeepValidationTests(unittest.TestCase):
    def test_observed_metadata_contracts_and_literal_expressions(self):
        content = (f'<Activity xmlns="{WF}" xmlns:x="{XAML}" xmlns:a="{SAC}" '
                   'xmlns:this="clr-namespace:" this:Subassembly.Width="2" '
                   'this:Subassembly.T="[%]"><x:Members>'
                   '<x:Property Name="Width" Type="InArgument(x:Double)"/>'
                   '<x:Property Name="T" Type="InArgument(x:SurfaceTarget)"/>'
                   '</x:Members><Flowchart><Flowchart.StartNode><FlowDecision '
                   'Condition="[If(x]"/></Flowchart.StartNode></Flowchart>'
                   '<a:CreateAuxPoint Positioning="DeltaXOnSurface"/>'
                   '</Activity>').replace('[%]', '[new PreviewElevationTarget(&quot;T&quot;, True)]').encode()
        pkg = SimpleNamespace(source_sha256='0'*64, entries={
            'a.xaml':content,
            'a.atc':b'<Category><DotNetClass Assembly="a.dll">Class</DotNetClass><Params><Width DataType="double">9</Width></Params></Category>',
            'a.cfg':b'<Configuration><CreatedWith><VersionNumber>1</VersionNumber></CreatedWith></Configuration>',
            'a.dll':b'opaque',
        })
        shallow = validate_package(pkg)
        self.assertTrue(shallow['valid'])
        deep = validate_package(pkg, deep=True)
        self.assertFalse(deep['valid'])
        self.assertEqual({d['code'] for d in deep['diagnostics']},
                         {'TARGET_PREVIEW_BINDING_MISMATCH','VB_EXPRESSION_UNBALANCED',
                          'PARAMETER_MIRROR_DEFAULT_MISMATCH','SURFACE_ARGUMENT_MISSING'})
        self.assertEqual(deep['audit']['compiled_sync'], 'not_verified')
        self.assertEqual(deep['audit']['assemblies'][0]['assembly'], 'a.dll')
        self.assertEqual(deep['audit']['cfg']['a.cfg']['VersionNumber'], '1')

    def test_vb_quotes_do_not_create_unbalanced_diagnostics(self):
        self.assertIsNone(expression_issue('[If(x, "a]" & """", "(b)")]'))
        self.assertIsNotNone(expression_issue('[Text("unclosed)]'))
        self.assertIsNone(expression_issue('a literal'))

    def test_availability_unproven_is_distinct_from_missing(self):
        data = (f'<Activity xmlns="{WF}" xmlns:x="{XAML}" xmlns:a="{SAC}">'
                '<Flowchart StartNode="{x:Reference root}">'
                '<FlowDecision x:Name="root" Condition="[True]" True="{x:Reference create}" False="{x:Reference join}"/>'
                '<FlowStep x:Name="create" Next="{x:Reference join}"><a:CreateAuxPoint PointNumber="AP1"/></FlowStep>'
                '<FlowStep x:Name="join"><a:CreateAuxLink StartPoint="AP1" EndPoint="AP9" LinkNumber="AL0"/></FlowStep>'
                '</Flowchart></Activity>').encode()
        pkg = SimpleNamespace(source_sha256='0'*64, entries={'a.xaml':data})
        report = validate_package(pkg, deep=True)
        codes = {d['code'] for d in report['diagnostics']}
        self.assertIn('PATH_AVAILABILITY_UNPROVEN', codes)
        self.assertIn('PATH_REFERENCE_MISSING', codes)
