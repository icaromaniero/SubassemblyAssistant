import unittest
from pkt_engine.activity_factory import argument_edits
from pkt_engine.xml_index import SAC, WF, XAML, XmlDocument
from pkt_engine.flow_edit import _apply, move_sequence_activity


class NativeOperationTests(unittest.TestCase):
    def test_native_setter_uses_existing_argument_roles(self):
        data = (f'<a:SetVariableValue xmlns="{WF}" xmlns:a="{SAC}" xmlns:x="{XAML}">'
                '<a:SetVariableValue.VariableName><OutArgument x:TypeArguments="x:Double">[Old]</OutArgument>'
                '</a:SetVariableValue.VariableName><a:SetVariableValue.VariableValue>'
                '<InArgument x:TypeArguments="x:Double">1</InArgument></a:SetVariableValue.VariableValue>'
                '</a:SetVariableValue>').encode()
        doc = XmlDocument(data)
        result = _apply(data, argument_edits(doc, doc.nodes[0], {'VariableName':'[New]','VariableValue':'[2+3]'}))
        self.assertEqual(result, data.replace(b'[Old]',b'[New]').replace(b'>1<',b'>[2+3]<'))

    def test_move_wraps_step_with_observed_sequence(self):
        data = (f'<Flowchart xmlns="{WF}" xmlns:a="{SAC}"><FlowStep><Sequence DisplayName="Shell">'
                '<a:SetMarkPointActivity ActivityId="1" PointNumber="P1"/>'
                '</Sequence></FlowStep><FlowStep><a:CreatePoint ActivityId="2" PointNumber="P2"/>'
                '</FlowStep></Flowchart>').encode()
        native = XmlDocument(data)
        result = move_sequence_activity(data, '1', '2', native, native.by_path['/0/0/0'], 'Mark', retarget_mark=True)
        root = XmlDocument(result)
        self.assertEqual([n.attributes.get('ActivityId') for n in root.nodes if 'ActivityId' in n.attributes], ['2','1'])
        self.assertEqual(root.by_path['/0/1/0'].attributes['DisplayName'], 'Mark')
        self.assertEqual(root.by_path['/0/1/0/1'].attributes['PointNumber'], 'P2')

    def test_move_retargets_mark_after_point_in_same_sequence(self):
        data = (f'<Flowchart xmlns="{WF}" xmlns:a="{SAC}"><FlowStep><Sequence DisplayName="Shell">'
                '<a:SetMarkPointActivity ActivityId="1" PointNumber="P1"/>'
                '<a:CreatePoint ActivityId="2" PointNumber="P2"/>'
                '<a:CreatePoint ActivityId="3" PointNumber="P3"/>'
                '</Sequence></FlowStep></Flowchart>').encode()
        native = XmlDocument(data)
        result = move_sequence_activity(data, '1', '2', native, native.by_path['/0/0/0'],
                                        'Mark', retarget_mark=True)
        root = XmlDocument(result)
        sequence = root.by_path['/0/0/0']
        self.assertEqual([root.by_path[path].attributes['ActivityId']
                          for path in sequence.children], ['2', '1', '3'])
        self.assertEqual(root.by_path['/0/0/0/1'].attributes['PointNumber'], 'P2')

    def test_native_xml_depth_allows_guarded_search_but_stays_bounded(self):
        from pkt_engine.errors import EngineError
        self.assertEqual(len(XmlDocument(b'<a>'*270+b'</a>'*270).nodes), 270)
        with self.assertRaisesRegex(EngineError, 'XML depth'):
            XmlDocument(b'<a>'*321+b'</a>'*321)
