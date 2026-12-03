import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name)

    def cli(self, *args):
        env = {**os.environ, 'PYTHONPATH': str(ROOT / 'src'), 'PYTHONIOENCODING':'utf-8'}
        return subprocess.run([sys.executable, '-m', 'pkt_engine', *map(str,args)],
                              env=env,capture_output=True,text=True,encoding='utf-8',cwd=ROOT)

    def test_errors_do_not_create_output(self):
        invalid = self.out/'invalid.pkt'
        invalid.write_bytes(b'broken')
        result = self.cli('validate',invalid)
        self.assertEqual(result.returncode,2)
        self.assertIn('error',json.loads(result.stderr))
        same = self.out/'same.pkt'
        with ZipFile(same,'w') as z:
            z.writestr('a.xaml', b'<Activity xmlns="http://schemas.microsoft.com/netfx/2009/xaml/activities"/>')
        self.assertEqual(self.cli('repack',same,same).returncode,2)
        patch = self.out/'bad.json'
        patch.write_text('{}')
        output = self.out/'absent.pkt'
        self.assertEqual(self.cli('repack',same,output,'--patch',patch).returncode,2)
        self.assertFalse(output.exists())

    def test_structural_failure_exit_one(self):
        invalid = self.out/'invalid.pkt'
        with ZipFile(invalid,'w') as z:
            z.writestr('a.xaml',b'<Broken>')
        result = self.cli('validate',invalid)
        self.assertEqual(result.returncode,1)
        self.assertFalse(json.loads(result.stdout)['valid'])
