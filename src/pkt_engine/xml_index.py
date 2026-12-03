"""Non-executing XML index. UTF-8 source spans are byte offsets, not characters."""
from dataclasses import dataclass, field
import re
from xml.parsers import expat

from .errors import EngineError

XAML = 'http://schemas.microsoft.com/winfx/2006/xaml'
WF = 'http://schemas.microsoft.com/netfx/2009/xaml/activities'
SAC = 'clr-namespace:Autodesk.SubassemblyComposer.ActivityLibrary;assembly=Subassembly.ActivityLibrary'
XML_MEMBERS = {'.xml', '.xaml', '.atc', '.cfg', '.pvd', '.emd', '.cdmd'}


def local(name):
    return name.rsplit('}', 1)[-1]


def expanded(name):
    return '{' + name.replace('|', '}', 1) if '|' in name else name


@dataclass
class Node:
    path: str
    tag: str
    attributes: dict
    namespaces: dict
    parent: str | None
    start: int
    start_end: int
    line: int
    spans: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    content: list = field(default_factory=list)
    text: str = ''
    text_end: int = 0
    end: int = 0
    self_closing: bool = False


class XmlDocument:
    def __init__(self, data, max_depth=320, max_nodes=200000):
        self.data = data
        self.editable = True
        work = data
        # Inspection accepts UTF-16 but editing refuses it; offsets then refer to
        # this explicitly exposed UTF-8 indexing buffer, not the original bytes.
        if data.startswith((b'\xff\xfe', b'\xfe\xff')) or data[:4] in (b'<\x00?\x00', b'\x00<\x00?'):
            self.editable = False
            try:
                codec = 'utf-16' if data[:2] in (b'\xff\xfe', b'\xfe\xff') else ('utf-16-le' if data[0] == 60 else 'utf-16-be')
                text = data.decode(codec)
                text = re.sub(r'(encoding\s*=\s*[\'"])utf-16(?:le|be)?', r'\1utf-8', text, count=1, flags=re.I)
                work = text.encode('utf-8')
            except UnicodeError as exc:
                raise EngineError(f'Invalid XML encoding: {exc}') from exc
        try:
            work.decode('utf-8-sig')
        except UnicodeError as exc:
            raise EngineError('Only UTF-8/UTF-16 XML is supported') from exc
        declaration = re.search(br'^\s*<\?xml[^>]*encoding\s*=\s*[\'"]([^\'"]+)', work.lstrip(b'\xef\xbb\xbf'), re.I)
        if declaration and declaration[1].lower() not in (b'utf-8', b'utf8', b'us-ascii'):
            raise EngineError('Unsupported XML encoding declaration')
        self.buffer = work
        self.nodes = []
        self.by_path = {}
        stack, pending_ns = [], {}
        parser = expat.ParserCreate(namespace_separator='|')

        def reject(*args):
            raise EngineError('DTD and entity declarations are prohibited')

        def namespace(prefix, uri):
            pending_ns[prefix or ''] = uri or ''

        def start(tag, attributes):
            if len(stack) >= max_depth or len(self.nodes) >= max_nodes:
                raise EngineError('XML depth/node limit exceeded')
            offset = parser.CurrentByteIndex
            quote, pos = None, offset
            while pos < len(work):
                c = work[pos]
                if quote is not None:
                    if c == quote:
                        quote = None
                elif c in (34, 39):
                    quote = c
                elif c == 62:
                    break
                pos += 1
            parent = stack[-1] if stack else None
            path = f'{parent.path}/{len(parent.children)}' if parent else '/0'
            ns = dict(parent.namespaces) if parent else {'xml': 'http://www.w3.org/XML/1998/namespace'}
            ns.update(pending_ns)
            pending_ns.clear()
            node = Node(path, expanded(tag), {expanded(k): v for k, v in attributes.items()},
                        ns, parent.path if parent else None, offset, pos + 1, parser.CurrentLineNumber)
            raw = work[offset:pos + 1]
            node.self_closing = raw.rstrip().endswith(b'/>')
            for m in re.finditer(br'([^\s=<>/]+)\s*=\s*([\'"])(.*?)\2', raw, re.S):
                name = m[1].decode('utf-8')
                if name == 'xmlns' or name.startswith('xmlns:'):
                    continue
                if ':' in name:
                    prefix, short = name.split(':', 1)
                    name = '{' + ns[prefix] + '}' + short
                node.spans[name] = (offset + m.start(3), offset + m.end(3))
            if parent:
                parent.children.append(path)
                parent.content.append({'child': path})
            self.nodes.append(node)
            self.by_path[path] = node
            stack.append(node)

        def end(tag):
            node = stack.pop()
            node.text_end = parser.CurrentByteIndex if not node.self_closing else node.start_end
            node.end = (work.index(b'>', parser.CurrentByteIndex) + 1
                        if not node.self_closing else node.start_end)

        def characters(value):
            if stack:
                node = stack[-1]
                node.text += value
                if node.content and isinstance(node.content[-1], str):
                    node.content[-1] += value
                else:
                    node.content.append(value)

        parser.StartNamespaceDeclHandler = namespace
        parser.StartElementHandler = start
        parser.EndElementHandler = end
        parser.CharacterDataHandler = characters
        parser.StartDoctypeDeclHandler = reject
        parser.EntityDeclHandler = reject
        parser.ExternalEntityRefHandler = reject
        try:
            parser.Parse(work, True)
        except (expat.ExpatError, ValueError, KeyError) as exc:
            if isinstance(exc, EngineError):
                raise
            raise EngineError(f'Invalid XML: {exc}') from exc

    def semantic(self):
        return {n.path: {'tag': n.tag, 'attributes': n.attributes, 'content': n.content, 'namespaces': n.namespaces}
                for n in self.nodes}
