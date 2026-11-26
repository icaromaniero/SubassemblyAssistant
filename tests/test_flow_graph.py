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
