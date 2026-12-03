import unittest

from pkt_engine.errors import EngineError
from pkt_engine.specification import expand_operations, validate_specification
from pkt_engine.parametric_geometry import Face, first_valid, numbered_code, query_horizontal_intersection


class ParametricTests(unittest.TestCase):
    def test_expand_repeat_with_code_numbering(self):
        spec = {
            'schema_version': 1, 'base': {'path': 'source.pkt', 'sha256': 'a'*64},
            'operations': [{'op': 'repeat', 'index': 'i', 'start': 7, 'count': 2, 'body': [
                {'op': 'patch', 'member': 'source.xaml', 'path': '/0/1', 'attribute': 'DisplayName',
                 'expected': 'old', 'value': {'code': {'prefix': 'P', 'index': '{{i}}', 'width': 3}}}
            ]}]
        }
        validate_specification(spec)
        self.assertEqual([op['value'] for op in expand_operations(spec['operations'])], ['P007', 'P008'])
        self.assertEqual(numbered_code('AP', 8, 3), 'AP008')

    def test_reject_invalid_specs_and_dependency_cycles(self):
        base = {'schema_version': 1, 'base': {'path': 'source.pkt', 'sha256': 'a'*64},
                'operations': [{'op': 'layout', 'chart': '/0/1'}]}
        for deps in ({'a': ['b'], 'b': ['a']}, {'a': ['missing']}):
            with self.assertRaises(EngineError):
                validate_specification({**base, 'dependencies': deps})
        with self.assertRaises(EngineError):
            validate_specification({**base, 'operations': [{'op': 'layuot'}]})

    def test_surface_search_uses_offset_bounds_and_stops(self):
        offsets = []
        def ground(x):
            offsets.append(x)
            return {2.0: 11, 3.0: 6, 4.0: 4}[x]
        faces = [Face(0, 8, 10), Face(1, 6, 8), Face(2, 4, 6)]
        result = first_valid(faces, lambda face: query_horizontal_intersection(face, 2, ground), None)
        self.assertEqual(result, (1, 6))
        self.assertEqual(offsets, [2, 3])
        self.assertEqual(first_valid(faces, lambda face: query_horizontal_intersection(face, 2, None), 'fallback'), 'fallback')

    def test_spec_cli_validates_without_sources_and_generation_requires_pin(self):
        from contextlib import redirect_stderr, redirect_stdout
        from hashlib import sha256
        from io import StringIO
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from zipfile import ZipFile

        from pkt_engine.cli import main
        from pkt_engine.xml_index import WF

        with TemporaryDirectory() as temp:
            folder = Path(temp)
            source = folder/'source.pkt'
            output = folder/'generated.pkt'
            path = folder/'spec.json'
            with ZipFile(source, 'w') as archive:
                archive.writestr('test.xaml', f'<Activity xmlns="{WF}" DisplayName="Old"/>')
            spec = {'schema_version':1, 'base':{'path':source.name,'sha256':'0'*64},
                    'operations':[{'op':'patch','member':'test.xaml','path':'/0',
                                   'attribute':'DisplayName','expected':'Old','value':'New'}]}
            path.write_text(json.dumps(spec), encoding='utf-8')
            with redirect_stdout(StringIO()):
                self.assertEqual(main(['validate-spec',str(path)]), 0)
            with redirect_stderr(StringIO()):
                self.assertEqual(main(['generate',str(path),str(output)]), 2)
            self.assertFalse(output.exists())
            spec['base']['sha256'] = sha256(source.read_bytes()).hexdigest()
            path.write_text(json.dumps(spec), encoding='utf-8')
            with redirect_stdout(StringIO()):
                self.assertEqual(main(['validate-spec',str(path),'--check-sources']), 0)
                self.assertFalse(output.exists())
                self.assertEqual(main(['generate',str(path),str(output)]), 0)
            with ZipFile(output) as archive:
                self.assertIn(b'DisplayName="New"', archive.read('test.xaml'))
