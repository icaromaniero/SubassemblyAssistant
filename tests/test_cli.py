import json
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / 'tests/fixtures/solo_atual.pkt'


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def cli(self, *args):
        env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src'), 'PYTHONIOENCODING':'utf-8'}
        return subprocess.run([sys.executable, '-m', 'pkt_engine', *map(str,args)],
                              env=env,capture_output=True,text=True,encoding='utf-8',cwd=ROOT)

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

    def test_errors_do_not_create_output(self):
        invalid = self.out/'invalid.pkt'
        invalid.write_bytes(b'broken')
        result = self.cli('validate',invalid)
        self.assertEqual(result.returncode,2)
        self.assertIn('error',json.loads(result.stderr))
        result = self.cli('repack',FIXTURE,FIXTURE)
        self.assertEqual(result.returncode,2)
        patch = self.out/'bad.json'
        patch.write_text('{}')
        output = self.out/'absent.pkt'
        self.assertEqual(self.cli('repack',FIXTURE,output,'--patch',patch).returncode,2)
        self.assertFalse(output.exists())

    def test_structural_failure_exit_one(self):
        invalid = self.out/'invalid.pkt'
        with ZipFile(invalid,'w') as z:
            z.writestr('a.xaml',b'<Broken>')
        result = self.cli('validate',invalid)
        self.assertEqual(result.returncode,1)
        self.assertFalse(json.loads(result.stdout)['valid'])
