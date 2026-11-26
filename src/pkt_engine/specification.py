"""Versioned, data-only specification validation and expansion."""
from graphlib import CycleError, TopologicalSorter
from importlib.resources import files
import json
import re

from .errors import EngineError
from .parametric_geometry import numbered_code

PLACEHOLDER = re.compile(r'\{\{([A-Za-z_]\w*)(?::0([1-9]|1[0-2]))?\}\}')
MAX_EXPANDED = 512


def load_specification(path):
    def unique_keys(items):
        result = {}
        for key, value in items:
            if key in result:
                raise EngineError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result

    def invalid_constant(token):
        raise EngineError(f'Invalid JSON constant: {token}')

    try:
        return json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique_keys,
                          parse_constant=invalid_constant)
    except (json.JSONDecodeError, RecursionError) as exc:
        raise EngineError(f'Invalid specification JSON: {exc}') from exc


def validate_specification(spec):
    """Check the JSON contract and return declared dependency order."""
    try:
        from jsonschema import Draft202012Validator
        from jsonschema.exceptions import ValidationError, best_match
    except ImportError as exc:
        raise EngineError('Install the project dependencies to use the parametric compiler') from exc

    schema = json.loads(files('pkt_engine').joinpath('specification.schema.json').read_text(encoding='utf-8'))
    try:
        error = best_match(Draft202012Validator(schema).iter_errors(spec))
    except RecursionError as exc:
        raise EngineError('Specification nesting exceeds validation limits') from exc
    if isinstance(error, ValidationError):
        path = '/'.join(map(str, error.absolute_path))
        raise EngineError(f'Specification /{path}: {error.message}')
    sources = {'base', *spec.get('sources', {})}
    if 'base' in spec.get('sources', {}):
        raise EngineError('Source alias base is reserved')
    templates = spec.get('templates', {})
    for name, template in templates.items():
        if template['package'] not in sources:
            raise EngineError(f'Unknown source for template {name}: {template["package"]}')
    dependencies = spec.get('dependencies', {})
    for name, needs in dependencies.items():
        if undeclared := set(needs)-dependencies.keys():
            raise EngineError(f'Undeclared dependencies for {name}: {sorted(undeclared)}')
    try:
        order = list(TopologicalSorter(dependencies).static_order())
    except CycleError as exc:
        raise EngineError(f'Dependency cycle: {exc.args[1]}') from exc

    def check(value):
        if isinstance(value, dict):
            if 'template' in value and isinstance(value['template'], str) and value['template'] not in templates:
                raise EngineError(f'Unknown template: {value["template"]}')
            if 'models' in value:
                model = value['models']
                if model['package'] not in sources:
                    raise EngineError(f'Unknown Flowchart model source: {model["package"]}')
                if value['op'] in ('decision', 'first_valid') and 'decision' not in model:
                    raise EngineError('Decision operation requires models.decision')
            if value.get('op') == 'patch' and ('attribute' in value) == ('text' in value):
                raise EngineError('Patch requires exactly one of attribute or text')
            if value.get('op') in ('declare', 'set_default'):
                is_variable = value['kind'] == 'variable'
                if ('scope' in value) != is_variable:
                    raise EngineError('Specify scope only for a workflow variable')
                if value['op'] == 'declare' and (('template' in value) != is_variable or
                                                  ('like' in value) == is_variable):
                    raise EngineError('Variable declaration requires template; parameter/target requires like')
                if not is_variable and 'default' not in value:
                    raise EngineError('Parameter or target operation requires default')
                if is_variable and 'display_name' in value:
                    raise EngineError('Workflow variables do not support display_name')
            for element in value.values():
                check(element)
        elif isinstance(value, list):
            for element in value:
                check(element)

    expanded = expand_operations(spec['operations'])
    for op in expanded:
        check(op)
    return order


def expand_operations(operations):
    """Expand bounded repetitions and interpolate only string values."""
    result = []

    def render(value, indexes):
        if isinstance(value, str):
            def substitute(match):
                name = match[1]
                if name not in indexes:
                    raise EngineError(f'Unknown repetition index: {name}')
                return str(indexes[name]).zfill(int(match[2] or 0))
            return PLACEHOLDER.sub(substitute, value)
        if isinstance(value, list):
            return [render(element, indexes) for element in value]
        if isinstance(value, dict):
            if set(value) == {'code'}:
                entry = render(value['code'], indexes)
                index = entry['index']
                if isinstance(index, str) and re.fullmatch(r'[0-9]{1,9}', index):
                    index = int(index)
                return numbered_code(entry['prefix'], index, entry.get('width', 0))
            return {key: expand_candidates(element, indexes) if key == 'candidates'
                    else render(element, indexes) for key, element in value.items()}
        return value

    def bindings(repetition, indexes):
        name = repetition['index']
        if name in indexes:
            raise EngineError(f'Repetition index is already in scope: {name}')
        start = repetition.get('start', 1)
        for index in range(start, start+repetition['count']):
            yield {**indexes, name: index}

    def expand_candidates(items, indexes):
        expanded = []
        for item in items:
            if 'repeat_candidates' in item:
                repetition = item['repeat_candidates']
                expanded.extend(render(repetition['body'], scope) for scope in bindings(repetition, indexes))
            else:
                expanded.append(render(item, indexes))
            if len(expanded) > 64:
                raise EngineError('Expanded first_valid candidate limit exceeded')
        return expanded

    work = 0

    def visit(items, indexes):
        nonlocal work
        for op in items:
            work += 1
            if work > 2*MAX_EXPANDED or len(result) >= MAX_EXPANDED:
                raise EngineError('Expanded operation limit exceeded')
            if op['op'] == 'repeat':
                for scope in bindings(op, indexes):
                    visit(op['body'], scope)
            else:
                result.append(render(op, indexes))

    visit(operations, {})
    return result
