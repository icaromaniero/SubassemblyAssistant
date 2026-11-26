import unittest

from pkt_engine.errors import EngineError
from pkt_engine.localization import localize_members, rename_flow_name
from pkt_engine.xml_index import SAC, WF, XAML


class LocalizationTests(unittest.TestCase):
    def test_labels_synchronize_and_code_bytes_remain(self):
        xaml = (f'<Activity xmlns="{WF}" xmlns:x="{XAML}" xmlns:a="{SAC}" '
                'xmlns:m="clr-namespace:Autodesk.SubassemblyComposer.WorkflowEngine;assembly=Subassembly.WorkflowEngine">'
                '<x:Members><x:Property Name="SideOption" Type="InArgument(x:String)">'
                '<x:Property.Attributes><m:DisplayName2Attribute DisplayName="Choice"/>'
                '</x:Property.Attributes></x:Property></x:Members>'
                '<a:CreatePoint ActivityId="7" DisplayName="Point" PointNumber="P1" PointCodes="[SideOption]"/>'
                '</Activity>').encode()
        atc = b'<Category><Params><SideOption DisplayName="Choice">1<Enum><opt DisplayName="Side">2</opt></Enum></SideOption></Params></Category>'
        entries = {'a.xaml':xaml,'a.atc':atc,'a.dll':b'original'}
        translations = {'inputs': {'SideOption': {'display_name':'Opção'}}, 'activities': {'7':'Ponto'},
                        'enums':[{'parameter':'SideOption','option':'opt','label':'Lado'}]}
        edits, proof = localize_members(entries, translations)
        self.assertEqual(edits['a.xaml'], xaml.replace(b'DisplayName="Choice"', 'DisplayName="Opção"'.encode())
                         .replace(b'DisplayName="Point"', b'DisplayName="Ponto"'))
        self.assertEqual(edits['a.atc'], atc.replace(b'DisplayName="Choice"', 'DisplayName="Opção"'.encode())
                         .replace(b'DisplayName="Side"', b'DisplayName="Lado"'))
        self.assertTrue(proof['nontranslated_bytes_preserved'])
        self.assertNotIn('a.dll', edits)

    def test_expression_message_refused(self):
        src = (f'<Activity xmlns="{WF}" xmlns:a="{SAC}">'
               '<a:CustomErrorReportActivity ActivityId="7" Message="[Compute()]"/></Activity>').encode()
        with self.assertRaises(EngineError):
            localize_members({'a.xaml':src}, {'messages':{'7':'Result'}})

    def test_flow_name_renames_only_reference_tokens(self):
        xaml = (f'<Activity xmlns="{WF}" xmlns:x="{XAML}"><Flowchart StartNode="{{x:Reference old}}">'
                '<FlowStep x:Name="old"/><x:Reference Name="old"/>'
                '<x:Reference>old</x:Reference></Flowchart></Activity>').encode()
        self.assertEqual(rename_flow_name(xaml, '/0/0', '/0/0/0', 'old', 'new'),
                         xaml.replace(b'Reference old', b'Reference new')
                         .replace(b'Name="old"', b'Name="new"').replace(b'>old<', b'>new<'))
