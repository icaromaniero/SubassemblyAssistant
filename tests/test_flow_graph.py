import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pkt_engine.flow_graph import read_graph,rewire_reference
from pkt_engine.errors import EngineError

W='http://schemas.microsoft.com/netfx/2009/xaml/activities'
X='http://schemas.microsoft.com/winfx/2006/xaml'

def xml(body):
    return (f'<Activity xmlns="{W}" xmlns:x="{X}"><Flowchart>{body}</Flowchart></Activity>').encode()

class GraphTests(unittest.TestCase):
    def test_reachability_and_rewire_preserve_other_bytes(self):
        data=xml('<Flowchart.StartNode><FlowStep x:Name="a"><FlowStep.Next><x:Reference>b</x:Reference></FlowStep.Next></FlowStep></Flowchart.StartNode><FlowStep x:Name="b"/><FlowStep x:Name="c"/>')
        graph=read_graph(data,'/0/0')
        self.assertEqual(len(graph.edges),2)
        self.assertEqual([d['code'] for d in graph.diagnostics],['UNREACHABLE'])
        changed=rewire_reference(data,'/0/0','/0/0/0/0','next','c')
        self.assertEqual(changed,data.replace(b'<x:Reference>b</x:Reference>',b'<x:Reference>c</x:Reference>'))

    def test_missing_and_cycles_are_rejected(self):
        data=xml('<Flowchart.StartNode><FlowStep x:Name="a"><FlowStep.Next><x:Reference>b</x:Reference></FlowStep.Next></FlowStep></Flowchart.StartNode><FlowStep x:Name="b"><FlowStep.Next><x:Reference>missing</x:Reference></FlowStep.Next></FlowStep>')
        self.assertIn('REFERENCE_MISSING',[d['code'] for d in read_graph(data,'/0/0').diagnostics])
        with self.assertRaises(EngineError):rewire_reference(data,'/0/0','/0/0/0/0','next','a')


class FlowStepInsertionTests(unittest.TestCase):
    def test_inline_edge_keeps_target_bytes_and_registers_new_step(self):
        from pkt_engine.flow_edit import insert_flow_step
        data = xml('''
          <Flowchart.StartNode><FlowStep x:Name="__ReferenceID0">
            <View><Point x:Key="ConnectorLocation">10,10 10,90</Point></View>
            <FlowStep.Next><FlowStep x:Name="__ReferenceID1">
              <View><Point x:Key="ShapeLocation">0,90</Point><Size x:Key="ShapeSize">20,10</Size><Point x:Key="ConnectorLocation">10,100 10,110</Point></View>
              <Action ActivityId="1" PointNumber="P1"/>
            </FlowStep></FlowStep.Next>
          </FlowStep></Flowchart.StartNode>
          <x:Reference>__ReferenceID0</x:Reference><x:Reference>__ReferenceID1</x:Reference>
        ''')
        # Serialização sintética para verificar o algoritmo, sem fixture externa.
        result = insert_flow_step(data, '/0/0', '/0/0/0/0', 'next',
                                  data, '/0/0', '/0/0/0/0/1/0')
        graph = read_graph(result, '/0/0')
        self.assertEqual(graph.diagnostics, [])
        self.assertEqual(len(graph.nodes), 3)
        self.assertIn(b'<Action ActivityId="1" PointNumber="P1"/>', result)
        self.assertIn(b'<Action ActivityId="2" PointNumber="P2"/>', result)
        self.assertIn(b'<x:Reference>__ReferenceID2</x:Reference>', result)


class FlowDecisionInsertionTests(unittest.TestCase):
    def test_two_arms_converge_on_original_node(self):
        from pkt_engine.flow_edit import insert_flow_decision
        step = lambda name, target: (
            f'<FlowStep x:Name="{name}"><View><Point x:Key="ShapeLocation">0,0</Point>'
            '<Size x:Key="ShapeSize">20,10</Size><Point x:Key="ConnectorLocation">10,10 10,90</Point>'
            f'</View><Action ActivityId="1"/><FlowStep.Next>{target}</FlowStep.Next></FlowStep>')
        ref = '<x:Reference>__ReferenceID2</x:Reference>'
        decision = ('<FlowDecision x:Name="__ReferenceID1" Condition="[True]"><View>'
                    '<Point x:Key="ShapeLocation">0,30</Point><Size x:Key="ShapeSize">20,10</Size>'
                    '<Point x:Key="TrueConnector">0,35 10,90</Point>'
                    '<Point x:Key="FalseConnector">20,35 10,90</Point></View>'
                    f'<FlowDecision.True><FlowStep x:Name="__ReferenceID2"/></FlowDecision.True>'
                    f'<FlowDecision.False>{ref}</FlowDecision.False></FlowDecision>')
        data = xml('<Flowchart.StartNode>'+step('__ReferenceID0', decision)
                   +'</Flowchart.StartNode>'+ref)
        r = insert_flow_decision(data, '/0/0', '/0/0/0/0', 'next', data, '/0/0',
                                 '/0/0/0/0/2/0', '[False]', '/0/0/0/0', '/0/0/0/0')
        graph = read_graph(r, '/0/0')
        self.assertEqual(graph.diagnostics, [])
        new = next(n for n in graph.nodes.values() if n.attributes.get('Condition') == '[False]')
        branches = [e for e in graph.edges if e.source == new.path]
        self.assertEqual({e.label for e in branches}, {'true', 'false'})
        self.assertEqual(len({e.target for e in branches}), 2)
        joins = [e.target for e in graph.edges if e.source in {b.target for b in branches}]
        self.assertEqual(len(set(joins)), 1)
        self.assertEqual(graph.nodes[joins[0]].attributes['Condition'], '[True]')
