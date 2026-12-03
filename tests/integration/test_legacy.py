"""Integration assertions preserved from the original Sprint 01 suite."""
import hashlib
import json
from pathlib import Path
import unittest
from zipfile import ZipFile

from pkt_engine.inventory import inspect_package
from pkt_engine.package import Package
from pkt_engine.validation import validate_package
from tests import test_cli, test_package

FIXTURES = Path(__file__).resolve().parents[1]/'fixtures'
FIXTURE = FIXTURES/'solo_atual.pkt'
MANIFEST = FIXTURES/'manifest.json'

@unittest.skipUnless(FIXTURE.is_file(), 'local solo_atual.pkt fixture required')
class LegacyCliTests(unittest.TestCase):
    setUp = test_cli.CliTests.setUp
    cli = test_cli.CliTests.cli

    def test_inspect_validate_compare_repack_end_to_end(self):
        inspected = self.cli('inspect',FIXTURE,'--summary')
        self.assertEqual(inspected.returncode,0,inspected.stderr)
        self.assertEqual(json.loads(inspected.stdout)['counts']['flowcharts'],1)
        valid = self.cli('validate',FIXTURE)
        self.assertEqual(valid.returncode,0,valid.stderr)
        self.assertEqual(json.loads(valid.stdout)['sac_opening'],'not_tested')
        output = self.out / 'roundtrip.pkt'
        repacked = self.cli('repack',FIXTURE,output)
        self.assertEqual(repacked.returncode,0,repacked.stderr)
        self.assertEqual(json.loads(repacked.stdout)['validation']['source_sha256'],hashlib.sha256(output.read_bytes()).hexdigest())
        compared = self.cli('compare',FIXTURE,output)
        self.assertEqual(compared.returncode,0,compared.stderr)
        self.assertTrue(json.loads(compared.stdout)['identical_content'])

    def test_real_patch_changes_only_requested_bytes_and_compare_exit_one(self):
        with ZipFile(FIXTURE) as z:
            member = next(n for n in z.namelist() if n.endswith('.xaml'))
            old = z.read(member)
        patch = self.out/'patch.json'
        patch.write_text(json.dumps([dict(member=member,path='/0',attribute='{clr-namespace:}Subassembly.AlturaMuro',expected='3',value='3.25')]),encoding='utf-8')
        output = self.out/'edited.pkt'
        run = self.cli('repack',FIXTURE,output,'--patch',patch)
        self.assertEqual(run.returncode,0,run.stderr)
        with ZipFile(output) as z:
            self.assertEqual(z.read(member),old.replace(b'this:Subassembly.AlturaMuro="3"',b'this:Subassembly.AlturaMuro="3.25"',1))
        diff = self.cli('compare',FIXTURE,output)
        self.assertEqual(diff.returncode,1,diff.stderr)
        self.assertEqual(len(json.loads(diff.stdout)['changed']),1)

@unittest.skipUnless(FIXTURE.is_file(), "local solo_atual.pkt fixture required")
class LegacyAnalysisTests(unittest.TestCase):
    def test_real_inventory_and_validation_statuses(self):
        p = Package.read(FIXTURE)
        inv = inspect_package(p)['inventory']
        self.assertEqual(len(inv['flowcharts']), 1)
        self.assertEqual(sum(n['type'] == 'CreatePoint' for n in inv['points']), 138)
        self.assertEqual(sum(n['type'] == 'AuxIntersection' for n in inv['points']), 30)
        self.assertEqual(len(inv['targets']), 3)
        self.assertTrue(inv['visual_metadata'])
        report = validate_package(p)
        self.assertEqual(report['sac_opening'], 'not_tested')
        self.assertEqual(report['civil3d_execution'], 'not_tested')


@unittest.skipUnless(MANIFEST.is_file(), "local fixture manifest required")
class LegacyRoundtripTests(unittest.TestCase):
    setUp = test_package.PackageTests.setUp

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
