"""Stable JSON CLI. 0=success/equal, 1=invalid/different, 2=operation/usage error."""
import argparse
from copy import copy
import json
from pathlib import Path
import sys
from types import MappingProxyType

from .package import Package
from .inventory import inspect_package
from .validation import validate_package
from .comparison import compare_packages
from .editing import patch_package
from .errors import EngineError


def main(argv=None):
    parser = argparse.ArgumentParser(prog='pkt-engine',description='Non-executing PKT inspection and controlled editing')
    commands = parser.add_subparsers(dest='command',required=True)
    inspect = commands.add_parser('inspect',help='Inventory members, XML and SAC objects')
    inspect.add_argument('input')
    inspect.add_argument('--summary',action='store_true')
    inspect.add_argument('--extract',metavar='NEW_DIRECTORY')
    validate = commands.add_parser('validate',help='Check initial structural rules')
    validate.add_argument('input')
    compare = commands.add_parser('compare',help='Compare internal bytes and XML structure')
    compare.add_argument('input')
    compare.add_argument('other')
    repack = commands.add_parser('repack',help='Write a new PKT, optionally applying a JSON patch list')
    repack.add_argument('input')
    repack.add_argument('output')
    repack.add_argument('--patch',metavar='JSON_FILE')
    args = parser.parse_args(argv)
    try:
        package = Package.read(args.input)
        code = 0
        if args.command == 'inspect':
            result = inspect_package(package)
            if args.summary:
                result.pop('inventory')
            if args.extract:
                result['extracted_to'] = str(package.extract(args.extract))
        elif args.command == 'validate':
            result = validate_package(package)
            code = 0 if result['valid'] else 1
        elif args.command == 'compare':
            result = compare_packages(package,Package.read(args.other))
            code = 0 if result['identical_content'] else 1
        else:
            replacements = {}
            if args.patch:
                patches = json.loads(Path(args.patch).read_text(encoding='utf-8-sig'))
                replacements = patch_package(package,patches)
            candidate = copy(package)
            candidate.entries = MappingProxyType({**package.entries,**replacements})
            validation = validate_package(candidate)
            if replacements and not validation['valid']:
                raise EngineError('Edited package fails structural validation; no output written: ' +
                                  ', '.join(d['code'] for d in validation['diagnostics'] if d['severity']=='error'))
            output = package.repack(args.output,replacements)
            written = Package.read(output)
            # repack verifies every candidate member byte before publication.
            validation['source_sha256'] = written.source_sha256
            result = {'output':str(output),'edited_members':sorted(replacements),
                      'comparison':compare_packages(package,written),
                      'validation':validation}
            code = 0 if validation['valid'] else 1
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return code
    except (EngineError,OSError,UnicodeError,json.JSONDecodeError) as exc:
        print(json.dumps({'error':str(exc)},ensure_ascii=True),file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
