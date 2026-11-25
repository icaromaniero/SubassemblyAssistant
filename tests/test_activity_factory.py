import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from pkt_engine.package import Package
from pkt_engine.xml_index import XmlDocument,local
from pkt_engine.activity_factory import extract_template,insert_activity
from pkt_engine.validation import validate_package
from pkt_engine.errors import EngineError


class FactoryTests(unittest.TestCase):
    def setUp(self):
        self.pkg=Package.read(Path(__file__).parent/'fixtures/solo_atual.pkt')
        self.member=next(n for n in self.pkg.entries if n.endswith('.xaml'))
        self.doc=XmlDocument(self.pkg.entries[self.member])

    def test_native_point_clone_keeps_existing_bytes_and_allocates_ids(self):
        source=next(n for n in self.doc.nodes if local(n.tag)=='CreatePoint' and n.attributes.get('AutoLink')=='True')
        target=next(n for n in self.doc.nodes if local(n.tag)=='Sequence' and not n.self_closing)
        result=insert_activity(self.pkg,extract_template(self.pkg,source.path),target.path)
        self.assertEqual(result['provenance']['source_sha256'],self.pkg.source_sha256)
        self.assertNotEqual(result['assigned']['ActivityId'],source.attributes['ActivityId'])
        self.assertNotEqual(result['assigned']['PointNumber'],source.attributes['PointNumber'])
        self.assertNotEqual(result['assigned']['AutoLinkGeometryName'],source.attributes['AutoLinkGeometryName'])
        self.assertEqual(result['bytes'].replace(result['bytes'][target.text_end:target.text_end+len(result['bytes'])-len(self.pkg.entries[self.member])],b'',1),self.pkg.entries[self.member])
        candidate=Package.read(Path(__file__).parent/'fixtures/solo_atual.pkt')
        from copy import copy
        from types import MappingProxyType
        candidate=copy(candidate); candidate.entries=MappingProxyType({**candidate.entries,self.member:result['bytes']})
        self.assertTrue(validate_package(candidate)['valid'])

    def test_reject_unknown_activity_context_and_positioning(self):
        source=next(n for n in self.doc.nodes if local(n.tag)=='CreatePoint')
        template=extract_template(self.pkg,source.path)
        with self.assertRaises(EngineError): extract_template(self.pkg,'/0')
        with self.assertRaises(EngineError): insert_activity(self.pkg,template,'/0')
        sequence=next(n for n in self.doc.nodes if local(n.tag)=='Sequence' and not n.self_closing)
        with self.assertRaises(EngineError):
            insert_activity(self.pkg,template,sequence.path,{'Positioning':'invented'})
