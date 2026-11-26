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


class PathAvailabilityTests(unittest.TestCase):
    def test_join_distinguishes_partial_and_missing_for_each_symbol_kind(self):
        from pkt_engine.flow_analysis import analyze_availability
        graph = xml('''
          <Flowchart.StartNode><FlowDecision x:Name="d">
            <FlowDecision.True><FlowStep x:Name="t"><FlowStep.Next><FlowStep x:Name="j"/></FlowStep.Next></FlowStep></FlowDecision.True>
            <FlowDecision.False><FlowStep x:Name="f"><FlowStep.Next><x:Reference>j</x:Reference></FlowStep.Next></FlowStep></FlowDecision.False>
          </FlowDecision></Flowchart.StartNode>
        ''')
        nodes = {n.attributes['{'+X+'}Name']: p for p, n in read_graph(graph, '/0/0').nodes.items()}
        common = {('point', 'P1')}
        partial = {('point', 'AP1'), ('link', 'AL1'), ('variable', 'v')}
        absent = ('point', 'P99')
        report = analyze_availability(graph, '/0/0', {nodes['t']: partial},
                                      {nodes['j']: common | partial | {absent}}, initial=common)
        self.assertEqual({(d['kind'], d['target']): d['code'] for d in report},
                         {**dict.fromkeys(partial, 'AVAILABILITY_UNPROVEN'), absent: 'REFERENCE_MISSING'})


class SubgraphCloneTests(unittest.TestCase):
    def test_clones_two_steps_and_remaps_internal_point_use(self):
        from pkt_engine.flow_edit import clone_subgraph
        step = lambda name, loc, activity, target: (
            f'<FlowStep x:Name="__ReferenceID{name}"><View><Point x:Key="ShapeLocation">0,{loc}</Point>'
            f'<Size x:Key="ShapeSize">20,10</Size><Point x:Key="ConnectorLocation">10,{loc+10} 10,{loc+40}</Point>'
            f'</View>{activity}<FlowStep.Next>{target}</FlowStep.Next></FlowStep>')
        last = '<FlowStep x:Name="__ReferenceID2"/>'
        middle = step(1, 40, '<Action ActivityId="2" LinkNumber="AL1" StartPoint="P1"/>', last)
        data = xml('<Flowchart.StartNode>'+step(0, 0, '<Action ActivityId="1" PointNumber="P1"/>', middle)
                   +'</Flowchart.StartNode><x:Reference>__ReferenceID2</x:Reference>')
        chart = '/0/0'
        entry = chart+'/0/0'
        exit_path = entry+'/2/0/2/0'
        result = clone_subgraph(data, chart, entry+'/2/0', 'next',
                                data, chart, entry, exit_path)
        self.assertEqual(read_graph(result, chart).diagnostics, [])
        self.assertEqual(len(read_graph(result, chart).nodes), 5)
        self.assertIn(b'ActivityId="3" PointNumber="P2"', result)
        self.assertIn(b'ActivityId="4" LinkNumber="AL2" StartPoint="P2"', result)


class NativeEdgeCases(unittest.TestCase):
    def test_attribute_reference_in_nested_chart_stays_in_its_chart(self):
        body = '''
          <Flowchart.StartNode>
            <FlowStep x:Name="outer" Next="{x:Reference out}">
              <Flowchart>
                <Flowchart.StartNode><FlowStep x:Name="inner" Next="{x:Reference end}"/></Flowchart.StartNode>
                <FlowStep x:Name="end"/>
              </Flowchart>
            </FlowStep>
          </Flowchart.StartNode>
          <FlowStep x:Name="out"/>
        '''
        data = xml(body)
        outer = read_graph(data, '/0/0')
        inner = read_graph(data, '/0/0/0/0/0')
        self.assertEqual(len(outer.nodes), 2)
        self.assertEqual(len(inner.nodes), 2)
        self.assertEqual(outer.diagnostics, [])
        self.assertEqual(inner.diagnostics, [])
        self.assertEqual(outer.edges[0].reference_attribute, 'Next')

    def test_native_extraction_reports_branch_local_and_missing_point(self):
        from pkt_engine.flow_analysis import analyze_native_availability
        from pkt_engine.xml_index import SAC
        data = xml(f'''
          <Flowchart.StartNode><FlowDecision xmlns:a="{SAC}" x:Name="d">
            <FlowDecision.True><FlowStep x:Name="t"><a:CreateAuxPoint PointNumber="AP1"/>
              <FlowStep.Next><FlowStep x:Name="j"><a:CreateAuxLink StartPoint="AP1" EndPoint="P99"/></FlowStep></FlowStep.Next>
            </FlowStep></FlowDecision.True>
            <FlowDecision.False><x:Reference Name="j"/></FlowDecision.False>
          </FlowDecision></Flowchart.StartNode>
        ''')
        report = analyze_native_availability(data, '/0/0')
        self.assertEqual({d['target']: d['code'] for d in report},
                         {'ap1': 'AVAILABILITY_UNPROVEN', 'p99': 'REFERENCE_MISSING'})


class ProgressiveRoutingTests(unittest.TestCase):
    def test_relocates_existing_step_without_forward_references(self):
        from pkt_engine.flow_edit import insert_progressive_decisions
        from pkt_engine.xml_index import XmlDocument
        ref=lambda name: f'<x:Reference>__ReferenceID{name}</x:Reference>'
        state=('<View><Point x:Key="ShapeLocation">0,0</Point><Size x:Key="ShapeSize">20,10</Size>'
               '<Point x:Key="ConnectorLocation">10,10 10,90</Point></View>')
        def step(name,target):
            return (f'<FlowStep x:Name="__ReferenceID{name}">{state}<Action/>'
                    f'<FlowStep.Next>{target}</FlowStep.Next></FlowStep>')
        tail=f'<FlowStep x:Name="__ReferenceID3">{state}<Action/></FlowStep>'
        decision=('<FlowDecision x:Name="__ReferenceID0" Condition="[True]">'
                  '<View><Point x:Key="ShapeLocation">0,0</Point><Size x:Key="ShapeSize">20,10</Size>'
                  '<Point x:Key="TrueConnector">0,5 10,90</Point><Point x:Key="FalseConnector">20,5 10,90</Point></View>'
                  f'<FlowDecision.True>{step(1,tail)}</FlowDecision.True>'
                  f'<FlowDecision.False>{step(2,ref(3))}</FlowDecision.False></FlowDecision>')
        chart='/0/0'
        data=xml('<Flowchart.StartNode>'+decision+'</Flowchart.StartNode>'+''.join(ref(i) for i in range(4)))
        root=chart+'/0/0'
        changed=insert_progressive_decisions(data,chart,root+'/1/0','next',data,chart,root,
                                            root+'/1/0',[('[False]',{})],
                                            success_via='__ReferenceID2')
        result=read_graph(changed,chart)
        self.assertEqual(result.diagnostics,[])
        by_path=XmlDocument(changed).by_path
        self.assertTrue(all(by_path[e.reference_path].start > by_path[e.target].start
                            for e in result.edges if e.reference_path))
        target=next(node.path for node in result.nodes.values()
                    if node.attributes.get('{'+X+'}Name')=='__ReferenceID2')
        self.assertEqual(sum(edge.target==target for edge in result.edges),2)
