"""Build Sprint 04 PKTs, SVGs and a reproducible verification summary."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'), str(ROOT)]

from pkt_engine.flow_graph import EDGES, read_graph
from pkt_engine.flow_layout import TYPES, VIEW_STATE, inspect_layout, organize_flowchart
from pkt_engine.package import Package
from pkt_engine.validation import validate_package
from pkt_engine.xml_index import WF, XAML, XmlDocument, local
from tests.flow_layout_samples import CHART, progressive

PILOTS = ('03A_FlowStep', '03B_Piloto01_Decisao', '03C_Piloto02_Consultas')
NATIVE_CHART = '/0/3'
SOLO_HASH = '48830b126b2f8450a7f3a1a7e83c16618d4053afa4b9c42c3f6eb25ef977dff1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _is_visual_leaf(doc, path, owners):
    node = doc.by_path[path]
    if node.tag != TYPES.get(node.attributes.get('{'+XAML+'}Key')):
        return False
    dictionary = doc.by_path[node.parent]
    state = doc.by_path.get(dictionary.parent)
    return bool(state and state.tag == VIEW_STATE and state.parent in owners)


def verify_layout(before, after, chart):
    """Verify graph identity and byte identity outside changed visual leaves."""
    original_graph, output_graph = read_graph(before, chart), read_graph(after, chart)
    require(original_graph.edges == output_graph.edges and original_graph.nodes.keys() == output_graph.nodes.keys(),
            'Layout changed workflow edges or nodes')
    original, edited = XmlDocument(before), XmlDocument(after)
    require(original.by_path.keys() == edited.by_path.keys(), 'Layout changed XML structure')
    owners = original_graph.nodes.keys() | {chart}
    restored = after
    differences = []
    for path, node in edited.by_path.items():
        initial = original.by_path[path]
        if node.text != initial.text:
            require(_is_visual_leaf(edited, path, owners), f'Unexpected text edit at {path}')
            differences.append((node.start_end, node.text_end, before[initial.start_end:initial.text_end]))
    for start, end, raw in sorted(differences, reverse=True):
        restored = restored[:start]+raw+restored[end:]
    require(restored == before, 'Nonvisual bytes changed')
    require(organize_flowchart(after, chart) == after, 'Layout is not byte-idempotent')
    previous, final = inspect_layout(before, chart), inspect_layout(after, chart)
    require(not final.diagnostics, f'Organized layout has conflicts: {final.diagnostics[:5]}')
    require({p: (b.width, b.height) for p,b in previous.boxes.items()} ==
            {p: (b.width, b.height) for p,b in final.boxes.items()}, 'Physical shape sizes changed')
    return previous, final


def write_svg(data, chart, layout, title, output):
    doc = XmlDocument(data)
    xs = [x for box in layout.boxes.values() for x in (box.x, box.right)]
    ys = [y for box in layout.boxes.values() for y in (box.y, box.bottom)]
    for route in layout.routes.values():
        xs.extend(x for x,_ in route)
        ys.extend(y for _,y in route)
    x, y = min(xs)-28, min(ys)-66
    width, height = max(380,max(xs)-x+28), max(160,max(ys)-y+32)
    root = ET.Element('svg', xmlns='http://www.w3.org/2000/svg',
                      viewBox=f'{x:g} {y:g} {width:g} {height:g}',
                      width=f'{width:g}', height=f'{height:g}', role='img')
    ET.SubElement(root, 'title').text = title
    ET.SubElement(root, 'rect', x=f'{x:g}', y=f'{y:g}', width=f'{width:g}', height=f'{height:g}', fill='#f6f8fc')
    ET.SubElement(root, 'text', x=f'{x+22:g}', y=f'{y+29:g}', fill='#182844',
                  attrib={'font-size':'17','font-family':'sans-serif','font-weight':'bold'}).text = title
    ET.SubElement(root, 'text', x=f'{x+22:g}', y=f'{y+48:g}', fill='#354864',
                  attrib={'font-size':'11','font-family':'sans-serif'}).text = (
        f'{len(layout.boxes)-1} nós · {len(layout.routes)} conectores · {len(layout.diagnostics)} diagnósticos')
    palette = {'true':'#0b785b', 'false':'#ad4d21'}
    defs = ET.SubElement(root, 'defs')
    for label, color in [('next','#4b6583'), *palette.items()]:
        marker = ET.SubElement(defs, 'marker', id=label, viewBox='0 0 8 8', refX='8', refY='4',
                               markerWidth='6', markerHeight='6', orient='auto')
        ET.SubElement(marker, 'path', d='M 0 0 L 8 4 L 0 8 Z', fill=color)
    for edge, route in layout.routes.items():
        key = edge.label if edge.label in palette else 'next'
        ET.SubElement(root, 'polyline', points=' '.join(f'{a:g},{b:g}' for a,b in route), fill='none',
                      stroke=palette.get(key,'#4b6583'),
                      attrib={'stroke-width':'1.4','marker-end':f'url(#{key})'})
    for path, box in layout.boxes.items():
        node = doc.by_path[path]
        decision = local(node.tag) == 'FlowDecision'
        label = ('Início' if path == chart else node.attributes.get('Condition') if decision else
                 next((doc.by_path[p].attributes['DisplayName'] for p in node.children
                       if 'DisplayName' in doc.by_path[p].attributes), None))
        label = label or node.attributes.get('{'+XAML+'}Name', local(node.tag))
        group = ET.SubElement(root, 'g')
        ET.SubElement(group,'title').text = f'{label} ({path})'
        ET.SubElement(group,'rect', x=f'{box.x:g}', y=f'{box.y:g}', width=f'{box.width:g}',
                      height=f'{box.height:g}', rx='5', fill='#ecdefd' if decision else '#ffffff',
                      stroke='#65418d' if decision else '#506986')
        cx, cy = box.center
        max_chars = max(4, int((box.width-12)/5.8))
        ET.SubElement(group,'text', x=f'{cx:g}', y=f'{cy+4:g}', fill='#182844',
                      attrib={'text-anchor':'middle','font-size':'11','font-family':'sans-serif'}).text = (
                          label if len(label)<=max_chars else label[:max_chars-1]+'…')
    ET.indent(root)
    ET.ElementTree(root).write(output, encoding='utf-8', xml_declaration=True)


def compiled_evidence(package):
    versions = {}
    atc = []
    dlls = {n: sha256(data).hexdigest() for n,data in package.entries.items() if n.lower().endswith('.dll')}
    for name, data in package.entries.items():
        if name.lower().endswith('.cfg'):
            versions.update({local(n.tag): n.text.strip() for n in XmlDocument(data).nodes
                             if local(n.tag) in ('ProductName', 'Version', 'VersionNumber')})
        elif name.lower().endswith('.atc'):
            atc.extend({'class':n.text.strip(), 'assembly':n.attributes.get('Assembly')}
                       for n in XmlDocument(data).nodes if local(n.tag) == 'DotNetClass')
    return {'cfg': versions, 'atc': atc, 'dll_sha256': dlls}


def audit_solo(path):
    package = Package.read(path)
    require(package.source_sha256 == SOLO_HASH, 'Unexpected Solo Reforçado PKT revision')
    reports = []
    for member, data in package.entries.items():
        if not member.lower().endswith('.xaml'):
            continue
        doc = XmlDocument(data)
        for chart in [n for n in doc.nodes if n.tag == '{'+WF+'}Flowchart']:
            graph = read_graph(data, chart.path)
            forms = Counter()
            for edge in graph.edges:
                if edge.reference_path is None:
                    form = 'inline'
                elif edge.reference_path == edge.source:
                    form = 'attribute_reference'
                elif edge.reference_attribute:
                    form = 'reference_element_name_attribute'
                else:
                    form = 'reference_element_text'
                forms[f'{edge.label}:{form}'] += 1
            unsupported = []
            owners = {chart.path: chart, **graph.nodes}
            for node in owners.values():
                if local(node.tag) == 'FlowSwitch':
                    unsupported.append({'path': node.path, 'property': 'FlowSwitch.Cases/Default'})
                for prop, label in EDGES.items():
                    kind, attribute = prop.split('.')
                    if local(node.tag) != kind:
                        continue
                    represented = [e for e in graph.edges if e.source == node.path and e.label == label]
                    explicit = [p for p in node.children if doc.by_path[p].tag == '{'+WF+'}'+prop and
                                (doc.by_path[p].children or doc.by_path[p].text.strip())]
                    if len(represented) != len(explicit)+(attribute in node.attributes):
                        unsupported.append({'path': node.path, 'property': prop})
            item = {'member': member, 'chart': chart.path, 'forms': dict(sorted(forms.items())),
                    'graph_diagnostics': graph.diagnostics, 'unsupported': unsupported}
            try:
                inspect_layout(data, chart.path)
            except ValueError as exc:
                item['layout_error'] = str(exc)
            reports.append(item)
    return {'sha256': package.source_sha256, 'charts': reports, 'compiled': compiled_evidence(package)}


def _evidence(before, after, chart, label, output, stem):
    previous, final = verify_layout(before, after, chart)
    write_svg(before, chart, previous, f'{label} · antes', output/f'{stem}_antes.svg')
    write_svg(after, chart, final, f'{label} · depois', output/f'{stem}_depois.svg')
    return {'nodes': len(final.boxes)-1, 'connectors': len(final.routes),
            'before': dict(sorted(Counter(d['code'] for d in previous.diagnostics).items())),
            'after': {}, 'idempotent': True, 'nonvisual_bytes_preserved': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=ROOT/'artifacts/sprint03_delivery')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--solo', type=Path, help='Optional exact Solo Reforçado base for edge audit')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    summary = {'pilots': []}
    for stem in PILOTS:
        base = Package.read(args.input/f'{stem}.pkt')
        member, = (name for name in base.entries if name.endswith('.xaml'))
        data = base.entries[member]
        edited = organize_flowchart(data, NATIVE_CHART)
        stats = _evidence(data, edited, NATIVE_CHART, stem, args.output, stem)
        target = base.repack(args.output/f'{stem}_Organizado.pkt', {member: edited})
        saved = Package.read(target)
        require(list(saved.entries) == list(base.entries), 'Package member list changed')
        require(all(saved.entries[n] == (edited if n == member else original)
                    for n, original in base.entries.items()), 'Unexpected package member bytes')
        report = validate_package(saved)
        require(report['valid'], f'Package failed validation: {report["diagnostics"]}')
        summary['pilots'].append({**stats, 'file': target.name, 'source_sha256': base.source_sha256,
                                  'sha256': saved.source_sha256, 'compiled': compiled_evidence(saved),
                                  'structural_validation': report['structural_validation'],
                                  'package_diagnostics': sorted({d['code'] for d in report['diagnostics']}),
                                  'sac_opening': report['sac_opening'], 'civil3d_execution': report['civil3d_execution']})
    source = progressive(30, spread=True)
    edited = organize_flowchart(source, CHART)
    (args.output/'sintetico_30_antes.xaml').write_bytes(source)
    (args.output/'sintetico_30_depois.xaml').write_bytes(edited)
    summary['synthetic'] = _evidence(source, edited, CHART, '30 decisões progressivas', args.output, 'sintetico_30')
    if args.solo:
        summary['solo_audit'] = audit_solo(args.solo)
    (args.output/'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
