from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from contextlib import redirect_stdout, redirect_stderr
import io
import json
import unittest

from pkt_engine.errors import EngineError
from pkt_engine.flow_graph import read_graph
from pkt_engine.flow_layout import organize_flowchart, inspect_layout
from pkt_engine.xml_index import XAML

from tests.flow_layout_samples import CHART, progressive, step, workflow


class FlowLayoutTests(unittest.TestCase):
    def test_linear_layout_is_vertical_and_idempotent(self):
        data = workflow(step('A', 'B')+step('B'), 'A')
        edited = organize_flowchart(data, CHART)
        layout = inspect_layout(edited, CHART)
        self.assertEqual(layout.diagnostics, ())
        boxes = list(layout.boxes.values())
        self.assertEqual(len({box.center[0] for box in boxes}), 1)
        self.assertEqual(organize_flowchart(edited, CHART), edited)
        self.assertEqual(read_graph(data, CHART).edges, read_graph(edited, CHART).edges)

    def test_30_decisions_and_fallback_leave_logic_unchanged(self):
        data = progressive(30)
        edited = organize_flowchart(data, CHART)
        layout = inspect_layout(edited, CHART)
        self.assertEqual(len(layout.boxes), 63)
        self.assertEqual(len(layout.routes), 92)
        self.assertEqual(layout.diagnostics, ())
        self.assertEqual(organize_flowchart(edited, CHART), edited)
        for route in layout.routes.values():
            self.assertTrue(all(a[0] == b[0] or a[1] == b[1] for a, b in pairwise(route)))
        long_runs = {a[0] for route in layout.routes.values() for a,b in pairwise(route)
                     if a[0] == b[0] and abs(a[1]-b[1]) > 500}
        self.assertGreater(len(long_runs), 20)
        self.assertEqual(read_graph(data, CHART).edges, read_graph(edited, CHART).edges)
        self.assertEqual(edited.count(b'Condition="[Query'), 30)
        self.assertEqual(edited.count(b'<WriteLine Text="[&quot;P1&quot;]" />'), 32)

    def test_local_keeps_fixed_boxes_and_unrelated_routes(self):
        initial = organize_flowchart(progressive(3), CHART)
        graph = read_graph(initial, CHART)
        hit = next(path for path, node in graph.nodes.items() if node.attributes.get(f'{{{XAML}}}Name') == 'Hit1')
        initial_layout = inspect_layout(initial, CHART)
        edited = organize_flowchart(initial, CHART, nodes=[hit])
        result = inspect_layout(edited, CHART)
        self.assertEqual(result.diagnostics, ())
        for path, box in initial_layout.boxes.items():
            if path != hit:
                self.assertEqual(result.boxes[path], box)
        for edge, route in initial_layout.routes.items():
            if hit not in (edge.source, edge.target):
                self.assertEqual(result.routes[edge], route)
        self.assertEqual(organize_flowchart(edited, CHART, nodes=[hit]), edited)

    def test_missing_connector_fails_without_guessing_serialization(self):
        data = workflow(step('A', 'B')+step('B'), 'A')
        data = data.replace(b'<av:PointCollection x:Key="ConnectorLocation">50,50 50,100</av:PointCollection>', b'')
        with self.assertRaisesRegex(EngineError, 'ConnectorLocation'):
            organize_flowchart(data, CHART)

    def test_cli_publishes_visual_edit_and_preserves_other_members(self):
        from pkt_engine.cli import main
        data = workflow(step('A', 'B')+step('B'), 'A')
        with TemporaryDirectory() as temp:
            root = Path(temp)
            src, dst = root/'source.pkt', root/'out.pkt'
            with ZipFile(src, 'w') as package:
                package.writestr('test.xaml', data)
                package.writestr('test.dll', b'opaque bytes')
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(['layout', str(src), str(dst)]), 0)
            self.assertEqual(json.loads(output.getvalue())['layout']['after'], [])
            with ZipFile(dst) as package:
                self.assertEqual(package.read('test.dll'), b'opaque bytes')
                self.assertEqual(package.read('test.xaml'), organize_flowchart(data, CHART))
            with redirect_stderr(io.StringIO()):
                self.assertEqual(main(['layout', str(src), str(dst), '--chart', '/0']), 2)
            self.assertEqual(src.read_bytes()[:2], b'PK')

    def test_diagnostics_find_existing_overlap_and_connector_hit(self):
        data = workflow(step('A', 'B')+step('B'), 'A')
        report = inspect_layout(data, CHART)
        self.assertEqual({entry['code'] for entry in report.diagnostics},
                         {'NODE_OVERLAP', 'CONNECTOR_HITS_NODE', 'CONNECTOR_ENDPOINT_MISMATCH'})

    def test_local_repositions_overlapping_selection_without_moving_start(self):
        graph_data = workflow(step('A', 'B')+step('B')+step('C', 'A', '20,160'), 'C')
        graph = read_graph(graph_data, CHART)
        selected = [p for p,n in graph.nodes.items() if n.attributes[f'{{{XAML}}}Name'] in ('A', 'B')]
        edited = organize_flowchart(graph_data, CHART, nodes=selected)
        before, after = inspect_layout(graph_data, CHART), inspect_layout(edited, CHART)
        self.assertEqual(after.boxes[CHART], before.boxes[CHART])
        self.assertNotEqual([after.boxes[p] for p in selected], [before.boxes[p] for p in selected])
        self.assertEqual(after.diagnostics, tuple(d for d in before.diagnostics if
                         not set(selected).intersection([*d.get('nodes',[]), d.get('source'),
                                                         d.get('target'), d.get('node')])))
        self.assertEqual(organize_flowchart(edited, CHART, nodes=selected), edited)

    def test_parent_layout_does_not_edit_nested_flowchart(self):
        from pkt_engine.xml_index import XmlDocument
        child = workflow(step('A', 'B')+step('B'), 'A')
        nested = child[child.index(b'<Flowchart '):child.rindex(b'</Activity>')]
        parent = workflow(step('Container'), 'Container')
        parent = parent.replace(b'<WriteLine Text="[&quot;P1&quot;]" />', nested, 1)
        edited = organize_flowchart(parent, CHART)
        self.assertIn(nested, edited)
        self.assertEqual(len(inspect_layout(edited, CHART).boxes), 2)
        nested_path = next(n.path for n in XmlDocument(edited).nodes
                           if n.path != CHART and n.tag.endswith('}Flowchart'))
        self.assertEqual(len(inspect_layout(edited, nested_path).boxes), 3)
