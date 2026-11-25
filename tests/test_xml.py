import unittest
from pkt_engine.xml_index import XmlDocument
from pkt_engine.editing import patch_xml
from pkt_engine.errors import EngineError


class XmlTests(unittest.TestCase):
    def test_patch_preserves_all_other_bytes_and_escapes_value(self):
        data = b'\xef\xbb\xbf<?xml version="1.0"?>\r\n<A xmlns:x="urn:x" x:v = \'old &amp; one\'><B/> <!--keep--> </A>'
        edited = patch_xml(data, [{'path': '/0', 'attribute': '{urn:x}v',
                                   'expected': 'old & one', 'value': 'new " & <\n'}])
        self.assertEqual(edited, data.replace(b'old &amp; one', b'new &quot; &amp; &lt;&#10;'))
        self.assertEqual(XmlDocument(edited).nodes[0].attributes['{urn:x}v'], 'new " & <\n')

    def test_leaf_text_edit_and_unchanged_entities(self):
        data = b'<A><B key="v">old &amp; x</B><B>keep</B></A>'
        edited = patch_xml(data, [{'path': '/0/0', 'text': True, 'expected': 'old & x', 'value': '[1 < 2]'}])
        self.assertEqual(edited, b'<A><B key="v">[1 &lt; 2]</B><B>keep</B></A>')
        self.assertEqual(patch_xml(data, []), data)
        self.assertEqual(patch_xml(data, [{'path': '/0/0', 'text': True, 'expected': 'old & x', 'value': 'old & x'}]), data)

    def test_refuse_stale_missing_and_duplicate_patches(self):
        data = b'<A v="one"><B/></A>'
        patch = {'path': '/0', 'attribute': 'v', 'expected': 'one', 'value': 'two'}
        for patches in [[dict(patch, expected='bad')], [dict(patch, path='/9')],
                        [dict(patch, attribute='missing')], [patch, patch],
                        [{'path': '/0', 'text': True, 'expected': '', 'value': 'x'}]]:
            with self.subTest(patches=patches), self.assertRaises(EngineError):
                patch_xml(data, patches)

    def test_malformed_selector_fields_fail_cleanly(self):
        for patch in [dict(path='/0',attribute=None,text=True,expected='old',value='new'),
                      dict(path='/0',attribute='v',text=False,expected='old',value='new')]:
            with self.subTest(patch=patch),self.assertRaises(EngineError):
                patch_xml(b'<A v="old">old</A>',[patch])

    def test_reject_identity_and_namespace_edits(self):
        data = b'<A xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml" x:Name="id" ActivityId="2"/>'
        for attr, expected in [('xmlns:x', 'http://schemas.microsoft.com/winfx/2006/xaml'),
                               ('{http://schemas.microsoft.com/winfx/2006/xaml}Name', 'id'), ('ActivityId', '2')]:
            with self.subTest(attr=attr), self.assertRaises(EngineError):
                patch_xml(data, [{'path': '/0', 'attribute': attr, 'expected': expected, 'value': 'other'}])

    def test_namespace_scopes_paths_and_byte_offsets(self):
        data = '<A xmlns:p="urn:a"><p:B label="ação"/><C xmlns:p="urn:b"><p:B/></C></A>'.encode()
        doc = XmlDocument(data)
        self.assertEqual([n.path for n in doc.nodes], ['/0','/0/0','/0/1','/0/1/0'])
        self.assertEqual(doc.nodes[-1].tag, '{urn:b}B')
        self.assertEqual(doc.nodes[-1].namespaces['p'], 'urn:b')
        self.assertEqual(data[doc.nodes[1].start:doc.nodes[1].end], '<p:B label="ação"/>'.encode())

    def test_reject_entities_malformed_and_depth_excess(self):
        for data in [b'<!DOCTYPE A [<!ENTITY a "boom">]><A>&a;</A>', b'<A>',
                     b'<A xmlns:p="u" p:x="1" p:x="2"/>', b'<A>'*300+b'</A>'*300]:
            with self.subTest(data=data[:60]), self.assertRaises(EngineError):
                XmlDocument(data)

    def test_comments_and_cdata_are_not_silently_destroyed(self):
        for data in [b'<A><![CDATA[old]]></A>', b'<A>old<!--comment--></A>']:
            with self.assertRaises(EngineError):
                patch_xml(data, [{'path': '/0', 'text': True, 'expected': 'old', 'value': 'new'}])

    def test_utf16_inspect_supported_edit_rejected(self):
        data = '<?xml version="1.0" encoding="utf-16"?><A v="one"/>'.encode('utf-16')
        self.assertEqual(XmlDocument(data).nodes[0].attributes['v'], 'one')
        with self.assertRaises(EngineError):
            patch_xml(data, [{'path': '/0', 'attribute': 'v', 'expected': 'one', 'value': 'two'}])

    def test_non_utf8_declaration_with_spaces_is_not_edited_as_utf8(self):
        data = b'<?xml version="1.0" encoding = "iso-8859-1"?><A v="old"/>'
        with self.assertRaises(EngineError):
            patch_xml(data,[{'path':'/0','attribute':'v','expected':'old','value':'ação'}])

    def test_all_observed_geometry_identity_forms_are_protected(self):
        for attr in ['AutoLinkGeometryName','StartPointName','EndPointName']:
            data = f'<A {attr}="old"/>'.encode()
            with self.subTest(attr=attr), self.assertRaises(EngineError):
                patch_xml(data,[{'path':'/0','attribute':attr,'expected':'old','value':'new'}])
            data = f'<A><A.{attr}>old</A.{attr}></A>'.encode()
            with self.subTest(element=attr), self.assertRaises(EngineError):
                patch_xml(data,[{'path':'/0/0','text':True,'expected':'old','value':'new'}])
