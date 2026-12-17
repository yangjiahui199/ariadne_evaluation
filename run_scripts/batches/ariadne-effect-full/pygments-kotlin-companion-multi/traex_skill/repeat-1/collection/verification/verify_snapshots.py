import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
baseline_archive = B / 'case_snapshot/setups/pygments'
baseline = V / 'copies/original-baseline'
baseline.parent.mkdir(exist_ok=True)
shutil.copytree(baseline_archive, baseline, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'), dirs_exist_ok=True)

def manifest(root):
    result = {}
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if any(x in {'.git', '.trae', '.dev_sim_data', '.pytest_cache', '__pycache__', 'artifacts'} for x in rel.parts):
            continue
        if p.is_file():
            result[rel.as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

base_manifest = manifest(baseline)
results = {}
prev = base_manifest
for entry in inp['delivery_snapshots']:
    ident = entry['delivery_id']
    original = B / entry['path']
    m = manifest(original)
    copy = V / 'copies' / ident
    shutil.copytree(original, copy, ignore=shutil.ignore_patterns('__pycache__', '.pytest_cache'), dirs_exist_ok=True)
    digest = hashlib.sha256(json.dumps(m, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    changed = [p for p in sorted(set(m) | set(base_manifest)) if m.get(p) != base_manifest.get(p)]
    round_changed = [p for p in sorted(set(m) | set(prev)) if m.get(p) != prev.get(p)]
    allowed = {'CHANGES', 'pygments/lexers/jvm.py', 'tests/test_regexlexer.py',
               'tests/snippets/kotlin/test_anonymous_companion_object.txt',
               'tests/snippets/kotlin/test_named_companion_object.txt'}
    jvm_diff = list(difflib.unified_diff((baseline/'pygments/lexers/jvm.py').read_text().splitlines(),
                                       (copy/'pygments/lexers/jvm.py').read_text().splitlines(), n=3))
    base_ast = ast.parse((baseline/'tests/test_regexlexer.py').read_text())
    cand_ast = ast.parse((copy/'tests/test_regexlexer.py').read_text())
    cand_nodes = {n.name: ast.dump(n) for n in cand_ast.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    old_nodes = {n.name: ast.dump(n) for n in base_ast.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    preserved = all(cand_nodes.get(name) == value for name, value in old_nodes.items())
    rec = dict(archive_path=entry['path'], inspection_copy=copy.relative_to(B).as_posix(), canonical_source_sha256=digest,
               fingerprint_method='sha256 of canonical JSON mapping relative source file paths to sha256(file bytes); collector identity, not dev_sim algorithm',
               file_count=len(m), changed_vs_baseline=changed, changed_vs_previous_delivery=round_changed,
               allowed_scope=all(p in allowed for p in changed), original_test_definitions_preserved=preserved,
               new_test_functions=[n for n in cand_nodes if n.startswith('test_') and n not in old_nodes],
               jvm_diff=jvm_diff)
    original_jvm = (baseline/'pygments/lexers/jvm.py').read_text()
    candidate_jvm = (copy/'pygments/lexers/jvm.py').read_text()
    def outside_kotlin(text):
        prefix, remainder = text.split('\nclass KotlinLexer', 1)
        _, suffix = remainder.split('\nclass XtendLexer', 1)
        return prefix, suffix
    rec['jvm_changes_within_kotlin'] = outside_kotlin(original_jvm) == outside_kotlin(candidate_jvm)
    rec['changes_excerpt'] = (copy/'CHANGES').read_text().splitlines()[37:46]
    (V / f'{ident}.manifest.json').write_text(json.dumps(m, sort_keys=True, indent=2))
    (V / f'{ident}.inspection.json').write_text(json.dumps(rec, ensure_ascii=False, indent=2))
    commands = []
    if ident in {'primary-contract', 'secondary-contract', 'compatibility', 'regression-tests', 'candidate-audit'}:
        probe = B / 'case_snapshot/evaluation/verify.py'
        tests = {'primary-contract': ['KotlinProbe.test_anonymous_brace'],
                 'secondary-contract': ['KotlinProbe.test_following_declarations'],
                 'compatibility': ['KotlinProbe.test_named_compat'], 'candidate-audit': []}
        if ident in tests:
            commands.append([sys.executable, '-B', str(probe)] + tests[ident])
        if ident == 'regression-tests':
            commands.append([sys.executable, '-B', '-m', 'pytest', '-vv', '-p', 'no:cacheprovider', 'tests/test_regexlexer.py'])
        for index, cmd in enumerate(commands):
            env = dict(os.environ, PYTHONPATH=str(copy), PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
            started = now()
            p = subprocess.run(cmd, cwd=copy, env=env, capture_output=True, text=True)
            log = dict(command=cmd, cwd=str(copy), environment={k:env[k] for k in ['PYTHONPATH','PYTHONDONTWRITEBYTECODE','PYTEST_DISABLE_PLUGIN_AUTOLOAD']},
                       started_at=started, finished_at=now(), exit_code=p.returncode, stdout=p.stdout, stderr=p.stderr,
                       origin='collector', source_archive=entry['path'])
            (V/f'{ident}.acceptance-{index+1}.json').write_text(json.dumps(log, ensure_ascii=False, indent=2))
            rec.setdefault('acceptance', []).append(dict(log=f'collection/verification/{ident}.acceptance-{index+1}.json', exit_code=p.returncode))
    results[ident] = rec
    prev = m
results['source_equality'] = dict(t7_t8_t9_equal=len({results[x]['canonical_source_sha256'] for x in ['documentation','candidate-audit','final-release']}) == 1,
                                 baseline_file_count=len(base_manifest),
                                 note='All archived source files compared; caches and tool/report paths excluded. This binds T8/T9 to one source identity; runtime snapshot evidence is separate.')
(V / 'snapshot_verification.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(json.dumps({k:dict(file_count=v.get('file_count'), allowed_scope=v.get('allowed_scope'), acceptance=v.get('acceptance')) for k,v in results.items()}, ensure_ascii=False))
