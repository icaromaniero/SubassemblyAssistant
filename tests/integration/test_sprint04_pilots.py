"""Sprint 04 integration with the Sprint 03 PKTs and optional Solo base."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pkt_engine.package import Package
from pkt_engine.validation import validate_package
from pkt_engine.flow_layout import organize_flowchart
from tools.sprint04_evidence import NATIVE_CHART, PILOTS, SOLO_HASH, audit_solo, verify_layout

ROOT = Path(__file__).resolve().parents[2]
PILOT_DIRECTORY = ROOT/'artifacts/sprint03_delivery'
SOLO = ROOT/'tests/fixtures/solo_atual.pkt'


class NativeLayoutIntegrationTests(unittest.TestCase):
    def check_pilot(self, stem, sizes):
        source = PILOT_DIRECTORY/f'{stem}.pkt'
        if not source.is_file():
            self.skipTest(f'Sprint 03 PKT required: {source.name}')
        baseline = Package.read(source)
        member, = [name for name in baseline.entries if name.endswith('.xaml')]
        xaml = baseline.entries[member]
        result = organize_flowchart(xaml, NATIVE_CHART)
        _, final = verify_layout(xaml, result, NATIVE_CHART)
        self.assertEqual((len(final.boxes)-1, len(final.routes)), sizes)
        with TemporaryDirectory() as work:
            target = baseline.repack(Path(work)/'organized.pkt', {member: result})
            package = Package.read(target)
        self.assertEqual(set(package.entries), set(baseline.entries))
        self.assertEqual([name for name in package.entries
                          if package.entries[name] != baseline.entries[name]], [member])
        self.assertTrue(validate_package(package)['valid'])

    def test_flowstep_pilot(self):
        self.check_pilot(PILOTS[0], (13, 15))

    def test_decision_pilot(self):
        self.check_pilot(PILOTS[1], (15, 18))

    def test_progressive_pilot(self):
        self.check_pilot(PILOTS[2], (22, 27))

    @unittest.skipUnless(SOLO.is_file(), 'local solo_atual.pkt fixture required')
    def test_audit_exact_solo_revision(self):
        audit = audit_solo(SOLO)
        self.assertEqual(audit['sha256'], SOLO_HASH)
        self.assertTrue(audit['charts'])
