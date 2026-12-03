import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless((ROOT/'tests/fixtures/manifest.json').is_file(), 'local fixture manifest required')
class DeliveryTests(unittest.TestCase):
    def test_reproducible_evidence_catalog_and_untouched_fixtures(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)/'evidence'
            run = subprocess.run([sys.executable,str(ROOT/'tools/verify_delivery.py'),'--output',str(output)],
                                 cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            summary = json.loads((output/'summary.json').read_text(encoding='utf-8'))
            self.assertEqual(len(summary['packages']),3)
            for item in summary['packages']:
                self.assertTrue(item['identical_internal_content'])
                self.assertTrue(item['fixture_unchanged'])
            catalog = json.loads((output/'SAC_ACTIVITY_CATALOG.json').read_text(encoding='utf-8'))
            createpoint = next(a for a in catalog['activities'] if a['name']=='CreatePoint')
            self.assertEqual(createpoint['occurrences'],482)
            self.assertIn('FromPoint',createpoint['attributes'])
            self.assertTrue(summary['edit_demo']['only_requested_value_changed'])
            for item in json.loads((ROOT/'tests/fixtures/manifest.json').read_text(encoding='utf-8')):
                self.assertEqual(hashlib.sha256((ROOT/'tests/fixtures'/item['fixture']).read_bytes()).hexdigest(),item['sha256'])
