"""Stable JSON CLI. 0=success/equal, 1=invalid/different, 2=operation/usage error."""
import argparse
from copy import copy
import json
from pathlib import Path
from importlib.resources import files
import sys
from types import MappingProxyType

from . import __version__
from .package import Package
from .inventory import inspect_package
from .validation import validate_package
from .comparison import compare_packages
from .editing import patch_package
from .localization import localize_members
from .errors import EngineError
from .flow_layout import inspect_layout, organize_flowchart
from .xml_index import WF, XmlDocument


def _error_payload(code, message, command=None):
    return {'schema_version': 1, 'code': code, 'command': command, 'error': message}


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        print(json.dumps(_error_payload('USAGE_ERROR', message), ensure_ascii=True), file=sys.stderr)
        raise SystemExit(2)


def _layout_replacements(package, args):
    members = [name for name in package.entries if name.lower().endswith('.xaml')]
    if args.member:
        if args.member not in members:
            raise EngineError(f'XAML member not found: {args.member}')
        members = [args.member]
    if len(members) != 1:
        raise EngineError('Select one XAML member with --member')
    member = members[0]
    data = package.entries[member]
    chart = args.chart
    if chart is None:
        candidates = [node.path for node in XmlDocument(data).nodes if node.tag == '{'+WF+'}Flowchart']
        if len(candidates) != 1:
            raise EngineError('Select one Flowchart with --chart')
        chart = candidates[0]
    edited = organize_flowchart(data, chart, nodes=args.node)
    before = inspect_layout(data, chart)
    after = inspect_layout(edited, chart)
    report = {'member': member, 'chart': chart, 'selected_nodes': args.node,
              'nodes': len(after.boxes)-1, 'connectors': len(after.routes),
              'before': before.diagnostics, 'after': after.diagnostics}
    return ({member: edited} if edited != data else {}), report


def main(argv=None):
    parser = JsonArgumentParser(prog='pkt-engine',description='Non-executing PKT inspection and controlled editing')
    parser.add_argument('--version', action='version', version=__version__)
    commands = parser.add_subparsers(dest='command',required=True)
    inspect = commands.add_parser('inspect',help='Inventory members, XML and SAC objects')
    inspect.add_argument('input')
    inspect.add_argument('--summary',action='store_true')
    inspect.add_argument('--extract',metavar='NEW_DIRECTORY')
    validate = commands.add_parser('validate',help='Check initial structural rules')
    validate.add_argument('input')
    validate.add_argument('--deep', action='store_true', help='Audit observed metadata, expressions and paths')
    compare = commands.add_parser('compare',help='Compare internal bytes and XML structure')
    compare.add_argument('input')
    compare.add_argument('other')
    repack = commands.add_parser('repack',help='Write a new PKT, optionally applying a JSON patch list')
    repack.add_argument('input')
    repack.add_argument('output')
    repack.add_argument('--patch',metavar='JSON_FILE')
    layout = commands.add_parser('layout',help='Organize one SAC Flowchart without changing workflow logic')
    layout.add_argument('input')
    layout.add_argument('output')
    layout.add_argument('--member',help='XAML member name (required for packages with several workflows)')
    layout.add_argument('--chart',help='Flowchart ordinal path (required when ambiguous)')
    layout.add_argument('--node',action='append',help='Flow node ordinal path for local layout, repeatable')
    spec = commands.add_parser('validate-spec', help='Validate a parametric JSON specification')
    spec.add_argument('input', type=Path)
    spec.add_argument('--check-sources', action='store_true', help='Compile and check in memory without writing a PKT')
    generate = commands.add_parser('generate', help='Compile a pinned parametric specification to a new PKT')
    generate.add_argument('input', type=Path)
    generate.add_argument('output', type=Path)
    localize = commands.add_parser('localize', help='Apply literal presentation translations to a new PKT')
    localize.add_argument('input')
    localize.add_argument('output')
    localize.add_argument('translations', type=Path)
    localize.add_argument('--language', choices=('pt-BR', 'en-US'), default='pt-BR')
    commands.add_parser('catalog', help='Return the packaged native activity catalog')
    args = parser.parse_args(argv)
    try:
        if args.command == 'catalog':
            print(files('pkt_engine').joinpath('activity_catalog.json').read_text(encoding='utf-8'))
            return 0
        if args.command in ('validate-spec', 'generate'):
            from .compiler import compile_specification, generate_specification
            from .specification import load_specification, validate_specification
            specification = load_specification(args.input)
            if args.command == 'generate':
                result = generate_specification(specification, args.input.resolve().parent, args.output)
            elif args.check_sources:
                _, _, result = compile_specification(specification, args.input.resolve().parent)
            else:
                result = {'valid': True, 'schema_version': 1, 'language': specification.get('language', 'pt-BR'),
                          'dependency_order': validate_specification(specification)}
            print(json.dumps(result, ensure_ascii=True, indent=2))
            return 0
        package = Package.read(args.input)
        code = 0
        if args.command == 'inspect':
            result = inspect_package(package)
            if args.summary:
                result.pop('inventory')
            if args.extract:
                result['extracted_to'] = str(package.extract(args.extract))
        elif args.command == 'validate':
            result = validate_package(package, deep=args.deep)
            code = 0 if result['valid'] else 1
        elif args.command == 'compare':
            result = compare_packages(package,Package.read(args.other))
            code = 0 if result['identical_content'] else 1
        else:
            replacements = {}
            layout_report = None
            localization_report = None
            if args.command == 'layout':
                replacements, layout_report = _layout_replacements(package, args)
            elif args.command == 'localize':
                from .specification import load_specification, validate_specification

                translations = load_specification(args.translations)
                validate_specification({
                    'schema_version': 1,
                    'base': {'path': package.source.name, 'sha256': package.source_sha256},
                    'operations': [{'op': 'layout', 'chart': '/0'}],
                    'translations': translations,
                })
                if args.language not in translations:
                    raise EngineError(f'Missing translation dictionary: {args.language}')
                replacements, localization_report = localize_members(package.entries,
                                                                      translations[args.language])
                localization_report['language'] = args.language
            elif args.patch:
                patches = json.loads(Path(args.patch).read_text(encoding='utf-8-sig'))
                replacements = patch_package(package,patches)
            candidate = copy(package)
            candidate.entries = MappingProxyType({**package.entries,**replacements})
            validation = validate_package(candidate)
            if (replacements or layout_report is not None or localization_report is not None) and not validation['valid']:
                raise EngineError('Edited package fails structural validation; no output written: ' +
                                  ', '.join(d['code'] for d in validation['diagnostics'] if d['severity']=='error'))
            output = package.repack(args.output,replacements)
            written = Package.read(output)
            # repack verifies every candidate member byte before publication.
            validation['source_sha256'] = written.source_sha256
            result = {'schema_version':1,'output':str(output),'edited_members':sorted(replacements),
                      'comparison':compare_packages(package,written),
                      'validation':validation}
            if layout_report is not None:
                result['layout'] = layout_report
            if localization_report is not None:
                result['localization'] = localization_report
            code = 0 if validation['valid'] else 1
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return code
    except (EngineError,OSError,UnicodeError,json.JSONDecodeError) as exc:
        code = 'IO_ERROR' if isinstance(exc, OSError) else 'OPERATION_ERROR'
        print(json.dumps(_error_payload(code, str(exc), args.command), ensure_ascii=True), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
