"""Bounded JSON-to-CLI adapter for an agent with an authorized local executor."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import __version__
from .errors import EngineError
from .specification import load_specification

COMMANDS = {
    'inspect_pkt': ('inspect', ('input',)),
    'validate_pkt': ('validate', ('input',)),
    'compare_pkt': ('compare', ('input', 'other')),
    'validate_spec': ('validate-spec', ('input',)),
    'generate_pkt': ('generate', ('input', 'output')),
    'organize_flowchart': ('layout', ('input', 'output')),
    'localize_pkt': ('localize', ('input', 'output', 'translations')),
    'get_activity_catalog': ('catalog', ()),
}
MAX_JSON_BYTES = 2 * 1024 * 1024
OPTIONS = {
    'inspect_pkt': {'summary'},
    'validate_spec': {'check_sources'},
    'organize_flowchart': {'member', 'chart', 'nodes'},
    'localize_pkt': {'language'},
}


def authorized_path(root, value, *, base=None, output=False):
    if not isinstance(value, str) or not value or '\x00' in value:
        raise EngineError('Expected a nonempty file path')
    path = (base or root) / value
    resolved = path.resolve()
    if not resolved.is_relative_to(root):
        raise EngineError('Path escapes the authorized workspace')
    if output:
        if path.is_symlink() or resolved.exists() or not resolved.parent.is_dir():
            raise EngineError('Expected a new output path in an existing directory')
        if resolved.suffix.lower() != '.pkt':
            raise EngineError('Output must have a .pkt extension')
    elif not resolved.is_file():
        raise EngineError('Input must be an existing file')
    return resolved


def bounded_json(path):
    if path.stat().st_size > MAX_JSON_BYTES:
        raise EngineError('JSON file exceeds the adapter limit')
    return load_specification(path)


def build_command(root, request):
    if not isinstance(request, dict) or not isinstance(request.get('operation'), str):
        raise EngineError('Expected a JSON object with operation')
    name = request['operation']
    if name not in COMMANDS:
        raise EngineError('Unknown operation')
    command, fields = COMMANDS[name]
    allowed = OPTIONS.get(name, set())
    if not set(fields) <= request.keys() or request.keys() - {'operation', *fields, *allowed}:
        raise EngineError('Missing or unsupported operation fields')
    paths = {field: authorized_path(root, request[field], output=field == 'output') for field in fields}
    argv = [command, *(str(paths[field]) for field in fields)]
    if name in ('generate_pkt', 'validate_spec'):
        spec = bounded_json(paths['input'])
        from .specification import validate_specification
        validate_specification(spec)
        for source in (spec['base'], *spec.get('sources', {}).values()):
            authorized_path(root, source['path'], base=paths['input'].parent)
    if 'translations' in paths:
        bounded_json(paths['translations'])
    if name == 'validate_pkt':
        argv.append('--deep')
    for field in sorted(allowed & request.keys()):
        value = request[field]
        if field in ('summary', 'check_sources'):
            if not isinstance(value, bool):
                raise EngineError(f'{field} must be boolean')
            if value:
                argv.append('--'+field.replace('_', '-'))
        elif field == 'nodes':
            if not isinstance(value, list) or len(value) > 300 or not all(isinstance(v, str) for v in value):
                raise EngineError('nodes must be a list of up to 300 strings')
            argv.extend('--node='+node for node in value)
        elif isinstance(value, str):
            argv.append('--'+field+'='+value)
        else:
            raise EngineError(f'{field} must be a string')
    return argv


def main(argv=None):
    parser = argparse.ArgumentParser(prog='pkt-assistant')
    parser.add_argument('--version', action='version', version=__version__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--timeout', type=int, choices=range(1, 601), metavar='1..600', default=300)
    parser.add_argument('request', help='JSON request file inside the workspace')
    args = parser.parse_args(argv)
    result = {'engine_version': __version__, 'adapter_schema_version': 1}
    try:
        root = args.workspace.resolve(strict=True)
        if not root.is_dir():
            raise EngineError('Workspace must be a directory')
        request = bounded_json(authorized_path(root, args.request))
        command = build_command(root, request)
        with TemporaryDirectory(prefix='pkt-assistant-') as isolated:
            run = subprocess.run([sys.executable, '-I', '-m', 'pkt_engine', *command],
                                 cwd=isolated, capture_output=True, text=True, encoding='utf-8',
                                 timeout=args.timeout, check=False)
        code = run.returncode
        payload = json.loads(run.stdout if code in (0, 1) else run.stderr)
        result.update(operation=request['operation'], exit_code=code, result=payload)
    except subprocess.TimeoutExpired:
        code = 2
        result.update(exit_code=code, error={'code': 'TIMEOUT', 'message': 'Execution time exceeded. Check whether a new output was published before retrying.'})
    except (EngineError, OSError, RuntimeError, ValueError) as exc:
        code = 2
        result.update(exit_code=code, error={'code': 'ADAPTER_ERROR', 'message': str(exc)})
    print(json.dumps(result, ensure_ascii=True))
    return code
