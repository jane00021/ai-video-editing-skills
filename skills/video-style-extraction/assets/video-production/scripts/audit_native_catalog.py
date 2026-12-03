"""Read-only catalog route/path audit. Does not import or run native engines."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(root, value):
    value = str(value).removeprefix('pkg://')
    p = Path(value)
    return p if p.is_absolute() else root / p


def audit(catalog):
    data = json.loads(catalog.read_text(encoding='utf-8-sig'))
    entries = data['entries']
    known = {e['uid'] for e in entries}
    rows = []
    for e in entries:
        root = Path(e['root'])
        m = e.get('metadata') or {}
        files, issues, notes = [], [], []

        def check(label, value):
            if not value:
                issues.append(f'{label}: missing')
                return None
            p = resolve(root, value)
            exists = p.is_file()
            files.append({'role': label, 'path': str(p), 'exists': exists,
                          'sha256': sha(p) if exists else None})
            if not exists:
                issues.append(f'{label}: file missing')
            return p if exists else None

        def entry(value, label='entrypoint'):
            if not value:
                issues.append(f'{label}: unresolved')
            elif ':' in value and not (len(value) > 1 and value[1] == ':'):
                module, symbol = value.split(':', 1)
                if e['source'] == 'codex-ab' and '.' not in module:
                    module = 'library.shared.runtime.' + module
                p = check(label, module.replace('.', '/') + '.py')
                if p:
                    try:
                        tree = ast.parse(p.read_text(encoding='utf-8-sig'))
                        for part in symbol.split('.'):
                            tree = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == part)
                    except (StopIteration, SyntaxError, AttributeError):
                        issues.append(f'{label}: symbol {symbol} not statically resolved')
            elif value.endswith(('.py', '.js')):
                check(label, value)
                if value.endswith('.js'):
                    notes.append('Browser entry: inspect source capture adapter; script is not a Python CLI')
            elif value.endswith('.svml'):
                check('scene-source', value)
                if e['source'] == 'commercial':
                    check('public-adapter', 'adapter.py')
                    check('worker', 'commercial_runtime/worker.py')
                    entry('commercial_runtime.special:hypit_render', 'encoded-build-provider')
                    notes.append('Public adapter render-group -> worker -> hypit_render. Requires instance bindings for tools.hypit_module, chrome, media/fonts and installed Node; not runtime-tested')
                else:
                    issues.append('SVML scene exists but renderer/adapter unresolved')
            elif e['source'] == 'codex-c':
                check('recipe-runtime', 'library/runtime.py')
                notes.append(f'Engine selector {value!r}; inspect Components/CLI in library/runtime.py for actual invocation')
            else:
                issues.append(f'{label}: selector {value!r}, execution adapter unresolved')

        recipe = None
        if e['kind'] == 'recipe':
            p = check('recipe', e.get('recipePath') or m.get('recipe'))
            if p:
                try:
                    recipe = json.loads(p.read_text(encoding='utf-8-sig'))
                except (ValueError, OSError) as exc:
                    issues.append(f'recipe unreadable: {exc}')
            recipe = recipe or {}
            bindings = recipe.get('bindings') or {}
            input_path = recipe.get('input') or m.get('input')
            if isinstance(bindings, dict):
                input_path = input_path or bindings.get('input')
            check('input', input_path)
            refs = recipe.get('componentRefs') or m.get('componentRefs') or []
            for ref in refs:
                uid = e['source'] + ':' + ref['id']
                if uid not in known:
                    issues.append(f'component missing in same source: {uid}')
            if isinstance(bindings, list):
                for b in bindings:
                    entry(b.get('provider'), 'binding-provider')
            else:
                entry(bindings.get('renderer') or e.get('entrypoint') or recipe.get('engine'))
            if not refs:
                notes.append('No componentRefs; inspect source recipe ownership manually')
        else:
            entry(e.get('entrypoint') or m.get('entrypoint') or m.get('entry'))
            contract = e.get('contractPath') or m.get('contract')
            if contract:
                check('contract', contract)
            elif m.get('input_schema'):
                check('input-schema', m['input_schema'])
                notes.append('No standalone contract; inspect input schema and native source for limits')
            else:
                issues.append('contract/schema: missing')
            if m.get('input_template'):
                check('input', m['input_template'])
            elif not m.get('parameterProfiles'):
                notes.append('Input/constructor contract requires manual inspection')
            for p in m.get('parameterProfiles', []):
                check('profile-input', p.get('input'))
                check('profile-recipe', p.get('recipe'))
        rows.append({'uid': e['uid'], 'kind': e['kind'], 'source': e['source'],
                     'routeStatus': 'needs-resolution' if issues else 'static-dependencies-found',
                     'files': files, 'issues': issues, 'notes': notes,
                     'freshRender': 'not-run', 'visualReview': 'not-performed'})
    return {'catalog': str(catalog.resolve()), 'catalogSha256': sha(catalog),
            'counts': dict(Counter(e['kind'] for e in entries)),
            'routeCounts': dict(Counter(r['routeStatus'] for r in rows)),
            'duplicateUids': [u for u, n in Counter(e['uid'] for e in entries).items() if n > 1],
            'scope': 'Static dependency/symbol checks only; no execution or style capability certification',
            'entries': rows}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--catalog', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    result = audit(a.catalog)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k != 'entries'}, ensure_ascii=False))
