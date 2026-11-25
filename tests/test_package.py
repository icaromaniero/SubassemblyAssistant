import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import warnings
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from pkt_engine.package import Package, Limits
from pkt_engine.errors import EngineError

FIXTURES = Path(__file__).parent / 'fixtures'


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def make(self, entries):
        path = self.root / 'input.pkt'
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with ZipFile(path, 'w', ZIP_DEFLATED) as z:
                z.comment = b'preserve comment'
                for name, value in entries:
                    if isinstance(name, str) and '\\' in name:
                        info = ZipInfo('placeholder')
                        info.filename = name
                        name = info
                    z.writestr(name, value)
        return path

    def test_real_roundtrips_preserve_every_member_and_source(self):
        for item in json.loads((FIXTURES / 'manifest.json').read_text(encoding='utf-8')):
            source = FIXTURES / item['fixture']
            with self.subTest(source=source):
                package = Package.read(source)
                output = self.root / source.name
                package.repack(output)
                with ZipFile(source) as a, ZipFile(output) as b:
                    self.assertEqual(a.namelist(), b.namelist())
                    self.assertEqual(a.comment, b.comment)
                    for x, y in zip(a.infolist(), b.infolist()):
                        self.assertEqual(a.read(x), b.read(y))
                        for attr in ['date_time', 'compress_type', 'comment', 'extra', 'external_attr']:
                            self.assertEqual(getattr(x, attr), getattr(y, attr))
                self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), item['sha256'])

    def test_no_overwrite_even_input_or_existing_output(self):
        path = self.make([('a.xaml', b'<A/>')])
        p = Package.read(path)
        before = path.read_bytes()
        with self.assertRaises(EngineError):
            p.repack(path)
        output = self.root / 'existing.pkt'
        output.write_bytes(b'KEEP')
        with self.assertRaises(EngineError):
            p.repack(output)
        self.assertEqual(output.read_bytes(), b'KEEP')
        self.assertEqual(path.read_bytes(), before)

    def test_extract_to_new_directory_preserves_bytes(self):
        p = Package.read(self.make([('sub/a.xaml', b'<A/>'), ('image.png', b'opaque')]))
        out = self.root / 'extracted'
        p.extract(out)
        self.assertEqual((out / 'sub/a.xaml').read_bytes(), b'<A/>')
        self.assertEqual((out / 'image.png').read_bytes(), b'opaque')
        with self.assertRaises(EngineError):
            p.extract(out)

    def test_reject_unsafe_duplicate_and_colliding_members(self):
        for names in [['../escape'], ['/absolute'], ['C:/ads'], ['a:ads'], ['a\\b'],
                      ['NUL'], ['a.'], ['a', 'A'], ['a', 'a'], ['a', 'a/b']]:
            with self.subTest(names=names):
                with self.assertRaises(EngineError):
                    Package.read(self.make([(n, b'x') for n in names]))

    def test_reject_symlink(self):
        info = ZipInfo('link')
        info.create_system = 3
        info.external_attr = 0o120777 << 16
        with self.assertRaises(EngineError):
            Package.read(self.make([(info, b'target')]))

    def test_limits_and_invalid_archive(self):
        p = self.make([('a', b'x' * 2000)])
        with self.assertRaises(EngineError):
            Package.read(p, Limits(max_member_bytes=100))
        with self.assertRaises(EngineError):
            Package.read(p, Limits(max_ratio=2))
        p.write_bytes(b'not ZIP')
        with self.assertRaises(EngineError):
            Package.read(p)

    def test_replacement_is_explicit_and_other_entries_untouched(self):
        p = Package.read(self.make([('a.xaml', b'<A/>'), ('asset', b'keep')]))
        out = self.root / 'out.pkt'
        p.repack(out, {'a.xaml': b'<A v="1"/>'})
        with ZipFile(out) as z:
            self.assertEqual(z.read('asset'), b'keep')
            self.assertEqual(z.read('a.xaml'), b'<A v="1"/>')
        with self.assertRaises(EngineError):
            p.repack(self.root / 'bad.pkt', {'missing': b'x'})
        self.assertFalse((self.root / 'bad.pkt').exists())
