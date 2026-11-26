"""Check a generated r7e PKT against the pinned base and write audit evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path

from sprint04_evidence import SOLO_HASH, write_svg
from pkt_engine.activity_factory import native_arguments
from pkt_engine.flow_graph import read_graph
from pkt_engine.flow_layout import inspect_layout, organize_flowchart
from pkt_engine.package import Package
from pkt_engine.validation import validate_package
from pkt_engine.xml_index import SAC, XAML, XmlDocument, local

CHART = '/0/3'
NAME = '{'+XAML+'}Name'
ALTERED = {'901', '2035', '2037', '2041', '2042', '2094'}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def report_diff(base, result, doc_before, doc_after):
    def diagnostics(report, doc):
        result = {}
        for item in report['diagnostics']:
            node = doc.by_path.get(item['path'])
            identity = node.attributes.get(NAME) or node.attributes.get('ActivityId') if node else None
            key = (item['code'], item['member'], identity or item['path'], item.get('target'),
                   item.get('kind'), item.get('message'))
            result[key] = item
        return result

    before = diagnostics(base, doc_before)
    after = diagnostics(result, doc_after)
    return {
        'base_counts': dict(Counter(item['code'] for item in before.values())),
        'inherited_counts': dict(Counter(before[key]['code'] for key in before.keys() & after.keys())),
        'resolved_counts': dict(Counter(before[key]['code'] for key in before.keys() - after.keys())),
        'introduced': [after[key] for key in after if key not in before],
    }


def verify(base, out, count):
    require(base.source_sha256 == SOLO_HASH, 'Base revision differs')
    require(base.entries.keys() == out.entries.keys(), 'The ZIP member list changed')
    changed = [name for name in base.entries if base.entries[name] != out.entries[name]]
    require(len(changed) == 1 and changed[0].endswith('.xaml'), 'Only the XAML member may change')
    member = changed[0]
    before, data = base.entries[member], out.entries[member]
    previous, doc = XmlDocument(before), XmlDocument(data)
    require(previous.nodes[0].attributes == doc.nodes[0].attributes, 'Root defaults or parameters changed')
    originals = {n.attributes['ActivityId']: n for n in previous.nodes if 'ActivityId' in n.attributes}
    activities = {n.attributes['ActivityId']: n for n in doc.nodes if 'ActivityId' in n.attributes}
    for ident in originals.keys()-ALTERED:
        a, b = originals[ident], activities[ident]
        require(before[a.start:a.end] == data[b.start:b.end], f'Unrelated activity changed: {ident}')
    require('901' not in activities, 'Prototype EG query remained active')
    marks = [n for n in doc.nodes if n.tag == '{'+SAC+'}SetMarkPointActivity']
    counts = Counter(n.attributes['MarkName'] for n in marks)
    require(all(n == 1 for n in counts.values()), f'Mark Point repeated: {counts}')
    binding = {n.attributes['MarkName']: n.attributes['PointNumber'] for n in marks}
    require(binding['InicioEmbutimento'] == 'P72' and binding['BaseMuro'] == 'P501', 'Mark binding differs')
    require(activities['2042'].parent == activities['2094'].parent
            and activities['2042'].start >= activities['2094'].end, 'The marker must follow point construction')
    p500 = native_arguments(doc, activities['2041'])
    require(p500['PointCodes'].text == '[CodigoP99]', 'P500 code must be a single variable reference')
    initializer = next(n for n in doc.nodes if n.attributes.get('VariableName') == 'CodigoP99')
    require(initializer.attributes['VariableType'] == 'String'
            and native_arguments(doc, initializer)['DefaultValue'].text == '[PrefixoLado + "99"]',
            'Unexpected fixed code definition')
    require(native_arguments(doc,activities['2094'])['DeltaX1'].text == '[-DistanciaPlataforma]'
            and p500['DeltaX1'].text == '[(R7eDegrau - 1) * AvancoBloco + DistanciaPlataforma]'
            and p500['DeltaY1'].text == '[R7eCota]', 'Platform width or face formula differs')
    embedment = native_arguments(doc, activities['2037'])['VariableValue'].text
    require(embedment == '[Math.Max(0.4,0.1*Math.Max(0,P1.Y-CotaInicioEmbutimento))]',
            'Unexpected embedment formula')

    graph = read_graph(data, CHART)
    original_graph = read_graph(before, CHART)
    require(not graph.diagnostics, f'Invalid Flowchart: {graph.diagnostics}')
    def topology(g):
        names = {path:n.attributes[NAME] for path,n in g.nodes.items()}
        names[CHART] = 'Start'
        return {(names[e.source], e.label):names[e.target] for e in g.edges}
    old, edges = topology(original_graph), topology(graph)
    require(all(edges[k] == v for k,v in old.items() if k != ('__ReferenceID128','true')),
            'An original edge outside the EG insertion changed')
    named = {n.attributes[NAME]:n for n in graph.nodes.values()}
    for key, old_node in ((n.attributes[NAME],n) for n in original_graph.nodes.values()):
        if key not in ('__ReferenceID128','__ReferenceID173'):
            require(old_node.attributes == named[key].attributes, f'Original flow node changed: {key}')
    require(doc.by_path[activities['2041'].parent].parent == named['__ReferenceID6'].path,
            'P500 must be created only at the EG success convergence')
    require(native_arguments(doc,activities['2035'])['VariableValue'].text ==
            '[If(R7eDegrau > 0, P500.Y, AP901.Y)]', 'The shared elevation must guard the branch-specific points')
    current = edges['__ReferenceID128','true']
    routes = []
    for index in range(1, count+1):
        pad = f'{index:02}'
        guard = edges[current,'next']
        require(named[guard].attributes['Condition'] == f'[AP6{pad}.IsValid()]',
                f'Missing surface-validity guard at {index}')
        intersection_step = edges[guard,'true']
        decision = edges[intersection_step,'next']
        require(edges[guard,'false'] == edges[decision,'false'], 'Invalid surface sample must skip the intersection')
        require(named[decision].attributes['Condition'] == f'[AP6{pad}.IsValid() AndAlso AP7{pad}.IsValid()]',
                f'Decision order or guards differ at {index}')
        prep = [n for n in doc.nodes if n.parent and doc.by_path[n.parent].parent == named[current].path
                and n.tag.startswith('{'+SAC+'}')]
        require([local(n.tag) for n in prep] ==
                ['CreateAuxPoint','CreateAuxPoint','CreateAuxLink','CreateAuxPoint'],
                f'Unexpected preparation at {index}')
        upper, lower, segment, query = prep
        intersections = [n for n in doc.nodes if n.parent and doc.by_path[n.parent].parent == named[intersection_step].path
                         and n.tag == '{'+SAC+'}AuxIntersection']
        require(len(intersections) == 1, f'Expected one guarded native intersection at {index}')
        cross = intersections[0]
        require(upper.attributes['FromPoint'] == lower.attributes['FromPoint'] == 'P1'
                and native_arguments(doc,upper)['DeltaX1'].text == f'[( {index} - 1 ) * AvancoBloco]'
                and native_arguments(doc,upper)['DeltaY1'].text == f'[-( {index} - 1 ) * AlturaBloco]'
                and native_arguments(doc,lower)['DeltaY1'].text == f'[-{index} * AlturaBloco]'
                and segment.attributes['StartPoint'] == upper.attributes['PointNumber']
                and segment.attributes['EndPoint'] == lower.attributes['PointNumber'],
                'Auxiliary face relies on unexpected geometry')
        args, iargs = native_arguments(doc,query), native_arguments(doc,cross)
        require(query.attributes['FromPoint'] == upper.attributes['PointNumber']
                and args['SurfaceTarget4'].text == '[EG]' and args['DeltaX4'].text == '[DistanciaPlataforma]'
                and iargs['Slope2'].text == '0' and iargs['IntersectionLinkPointSlope_ExtendFirstLink'].text == 'False'
                and iargs['IntersectionLinkPointSlope_FirstLink'].text == segment.attributes['LinkNumber']
                and iargs['IntersectionLinkPointSlope_Point'].text == query.attributes['PointNumber'],
                'Surface or horizontal-intersection binding differs')
        success = edges[decision,'true']
        require(edges[success,'next'] == '__ReferenceID6', 'A hit must converge directly without later queries')
        writes = [native_arguments(doc,n) for n in doc.nodes if n.tag == '{'+SAC+'}SetVariableValue'
                  and n.parent and doc.by_path[n.parent].parent == named[success].path]
        require([(a['VariableName'].text,a['VariableValue'].text) for a in writes]
                == [('[R7eDegrau]',str(index)),('[R7eCota]',f'[AP7{pad}.Y - P1.Y]')],
                'A success must define both variables before the common platform')
        routes.append({'degrau':index,'preparacao':current,'guarda_eg':guard,'intersecao':intersection_step,'decisao':decision,'sucesso':success})
        current = edges[decision,'false']
    require(edges[current,'next'] == '__ReferenceID130', 'Fallback must use the original fixed-height branch')
    require(edges['__ReferenceID128','false'] == '__ReferenceID130'
            and edges['__ReferenceID127','true'] == '__ReferenceID129'
            and edges['__ReferenceID4','true'] == '__ReferenceID5', 'Profile, fixed-height or Layout priority changed')

    layout = inspect_layout(data, CHART)
    require(not layout.diagnostics and organize_flowchart(data, CHART) == data, 'Layout conflict or non-idempotence')
    validation = validate_package(out, deep=True)
    require(validation['valid'], f'Structural errors: {validation["diagnostics"]}')
    delta = report_diff(validate_package(base,deep=True),validation,previous,doc)
    require(not [d for d in delta['introduced'] if d['code'] == 'PATH_REFERENCE_MISSING'
                 or d.get('target','').startswith(('ap4','ap5','ap6','ap7','ap8','al8','r7e'))],
            f'Unexpected missing or unavailable search dependency: {delta["introduced"]}')
    return validation, {
        'base_sha256':base.source_sha256,'output_sha256':out.source_sha256,'member_changes':changed,
        'preserved_activity_count':len(originals.keys()-ALTERED),'nodes':len(graph.nodes),'edges':len(graph.edges),
        'diagnostic_delta':delta,'marks':binding,'layout_conflicts':0,'layout_idempotent':True,
        'search_routes':routes,'fallback':current,
    }, data, layout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',type=Path,required=True)
    parser.add_argument('--output-pkt',type=Path,required=True)
    parser.add_argument('--count',type=int,choices=(3,30),required=True)
    parser.add_argument('--evidence',type=Path,required=True)
    args = parser.parse_args()
    validation, comparison, data, layout = verify(Package.read(args.base),Package.read(args.output_pkt),args.count)
    prefix = args.evidence/f'r7e_{args.count:02}'
    for suffix, report in (('validacao',validation),('comparacao',comparison)):
        prefix.with_name(f'{prefix.name}_{suffix}.json').write_text(
            json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    write_svg(data, CHART, layout, f'Solo Reforçado r7e · {args.count} degraus', prefix.with_suffix('.svg'))
    print(json.dumps({k:v for k,v in comparison.items() if k != 'search_routes'},ensure_ascii=False))


if __name__ == '__main__':
    main()
