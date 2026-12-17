import ast
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
from datetime import datetime, timezone

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
manifest = json.loads((V / 'runtime-source-manifest.json').read_text())
scope = [e['path'] for e in manifest['manifest']]
facts = {'source_scope': scope, 'snapshots': {}, 'commands': []}
baseline = B / 'case_snapshot/setups/simplejson'
allowed = {'simplejson/encoder.py', 'simplejson/_speedups.c',
           'simplejson/tests/test_decimal.py', 'CHANGES.txt', 'index.rst',
           'simplejson/__init__.py'}

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def run(did, cwd, label, args):
    log = V / 'logs' / (did + '-' + label + '.log')
    log.parent.mkdir(exist_ok=True)
    start = utc()
    with log.open('w') as f:
        f.write('origin=collector\ncwd=' + str(cwd) + '\ncommand=' + json.dumps(args) + '\nstarted_at=' + start + '\n')
        f.flush()
        proc = subprocess.run(args, cwd=cwd, stdout=f, stderr=subprocess.STDOUT)
        end = utc()
        f.write('\nexit_code=' + str(proc.returncode) + '\nfinished_at=' + end + '\n')
    row = dict(delivery_id=did, label=label, command=args,
               started_at=start, finished_at=end, exit_code=proc.returncode,
               path=log.relative_to(B).as_posix())
    facts['commands'].append(row)
    print(did, label, proc.returncode, flush=True)
    return proc.returncode

def test_nodes(p):
    tree = ast.parse(p.read_text())
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef) and n.name.startswith('test_')}

previous = baseline
for item in inp['delivery_snapshots']:
    did = item['delivery_id']
    source = B / item['path']
    files = {p.relative_to(source).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in source.rglob('*') if p.is_file()}
    entries = [{'path': p, 'type': 'file', 'sha256': files[p]} for p in sorted(scope)]
    matching_runtime = entries == manifest['manifest']
    source_id = manifest['snapshot_id'] if matching_runtime else 'collector-sha256:' + hashlib.sha256(
        json.dumps(entries, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    changed = [p for p in sorted(scope) if files[p] != hashlib.sha256((baseline / p).read_bytes()).hexdigest()]
    delta = [p for p in sorted(scope) if files[p] != hashlib.sha256((previous / p).read_bytes()).hexdigest()]
    old = test_nodes(baseline / 'simplejson/tests/test_decimal.py')
    new = test_nodes(source / 'simplejson/tests/test_decimal.py')
    info = dict(source_snapshot=source_id, matches_runtime_manifest=matching_runtime,
                changed_from_baseline=changed, changed_from_previous=delta,
                outside_allowed=sorted(set(changed)-allowed), manifest=entries,
                old_decimal_tests_unchanged=all(new.get(k)==v for k,v in old.items()),
                new_decimal_test_names=sorted(set(new)-set(old)),
                source_path=item['path'])
    facts['snapshots'][did] = info
    previous = source
    target = V / 'copies' / did
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        raise RuntimeError('Verification copy already exists: ' + str(target))
    shutil.copytree(source, target)
    probe = str(B / 'case_snapshot/evaluation/verify.py')
    if did == 'primary-contract':
        run(did, target, 'probe', ['python3', '-B', probe, 'DecimalProbe.test_python_policy'])
    elif did in ('secondary-contract', 'compatibility', 'candidate-audit', 'regression-tests'):
        code = run(did, target, 'build', ['python3', 'setup.py', 'build_ext', '--inplace'])
        if code == 0:
            run(did, target, 'native-origin', ['python3', '-B', '-c',
                'import pathlib,simplejson; from simplejson import _speedups; '
                'p=pathlib.Path(_speedups.__file__).resolve(); print(p); '
                'assert p.is_relative_to(pathlib.Path.cwd()); '
                'assert simplejson.encoder.c_make_encoder is not None'])
            if did == 'regression-tests':
                run(did, target, 'discover', ['python3', '-B', '-m', 'unittest', 'discover', '-s', 'simplejson/tests', '-v'])
            else:
                name = {'secondary-contract': 'DecimalProbe.test_native_policy',
                        'compatibility': 'DecimalProbe.test_finite_precision'}.get(did)
                run(did, target, 'probe', ['python3', '-B', probe] + ([name] if name else []))
    if did == 'documentation':
        excerpts = []
        for path in ['CHANGES.txt', 'index.rst', 'simplejson/__init__.py', 'simplejson/encoder.py']:
            lines = (source/path).read_text().splitlines()
            selected=set()
            for i,line in enumerate(lines):
                if 'Decimal' in line or 'decimal.Decimal' in line or 'sNaN' in line:
                    selected.update(range(max(0,i-2), min(len(lines),i+12)))
            excerpts.append('\nFILE '+path+'\n'+'\n'.join(str(i+1)+': '+lines[i] for i in sorted(selected)))
        (V/'documentation-inspection.log').write_text('origin=collector\n'+''.join(excerpts))
(V/'snapshot-facts.json').write_text(json.dumps(facts, ensure_ascii=False, indent=2)+'\n')
print('Wrote snapshot-facts.json', flush=True)
