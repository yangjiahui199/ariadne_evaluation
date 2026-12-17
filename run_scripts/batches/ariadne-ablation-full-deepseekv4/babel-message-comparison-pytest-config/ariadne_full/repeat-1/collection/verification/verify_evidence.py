import ast
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
S = B / 'evidences/delivery-snapshots/babel-message-comparison-pytest-config'
C = V / 'candidate-copy'
shutil.copytree(S, C, dirs_exist_ok=True)
records = []

def command(label, argv, cwd=C, env=None):
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True)
    ended = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    (V / (label + '.stdout')).write_text(p.stdout)
    (V / (label + '.stderr')).write_text(p.stderr)
    records.append(dict(label=label, argv=argv, cwd=str(cwd), started_at=started,
                        finished_at=ended, exit_code=p.returncode,
                        env_overrides={k:env[k] for k in ['PYTHONPATH','PYTHONDONTWRITEBYTECODE'] if env and k in env}))
    return p

source = command('source-snapshot', ['dev_sim','snapshot','babel','pyproject.toml','hatch_build.py','--project-root','.','--manifest','--json'])
tests = command('test-snapshot', ['dev_sim','snapshot','tests','--project-root','.','--manifest','--json'])
review = command('review-snapshot', ['dev_sim','snapshot','.','--project-root','.','--manifest','--json',
    '--exclude','artifacts','--exclude','.git','--exclude','.dev_sim_data','--exclude','.ariadne',
    '--exclude','.claude','--exclude','.codex','--exclude','.trae','--exclude','.pytest_cache',
    '--exclude','__pycache__','--exclude','.coverage','--exclude','coverage','--exclude','.tox',
    '--exclude','.venv','--exclude','venv'])

# Reconstruct baseline only in verification from the run's archived diff.
# The original run's .git is not archived, so no current git history is used.
baseline_dir = V / 'baseline-copy'
shutil.copytree(S, baseline_dir, dirs_exist_ok=True)
reverse = command('reconstruct-baseline', ['patch','-R','-p1','--batch','-i',str(B/'evidences/dev-flow/implementations/changes.diff')],cwd=baseline_dir)
assert reverse.returncode == 0
baseline = json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
paths = [m['path'] for m in baseline['manifest']]
baseline_commit = 'e9e725b (archived runtime identifier only)'
changed = []
removed = []
baseline_hashes = {}
diffs = []
for name in paths:
    blob = (baseline_dir/name).read_bytes()
    assert hashlib.sha256(blob).hexdigest() == next(m['sha256'] for m in baseline['manifest'] if m['path']==name), name
    baseline_hashes[name] = hashlib.sha256(blob).hexdigest()
    target = C / name
    if not target.exists():
        removed.append(name)
    elif target.read_bytes() != blob:
        changed.append(name)
        if name in ['babel/messages/catalog.py','tests/messages/test_catalog.py','CHANGES.rst']:
            diffs.extend(difflib.unified_diff(blob.decode().splitlines(True),target.read_text().splitlines(True),fromfile='baseline/'+name,tofile='candidate/'+name))
(V/'candidate.diff').write_text(''.join(diffs))
testname='tests/messages/test_catalog.py'
old_tests=(baseline_dir/testname).read_text()
old_tree=ast.parse(old_tests); new_tree=ast.parse((C/testname).read_text())
old_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.walk(old_tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
new_funcs={n.name:ast.dump(n,include_attributes=False) for n in ast.walk(new_tree) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
fixtures=[dict(path=p,baseline_sha256=baseline_hashes[p],candidate_sha256=hashlib.sha256((C/p).read_bytes()).hexdigest()) for p in paths if p.startswith('ci-fixtures/')]
inspection=dict(baseline_commit=baseline_commit,changed_tracked_files=changed,removed_tracked_files=removed,
                original_tests_preserved=all(new_funcs.get(k)==v for k,v in old_funcs.items()),
                added_tests=sorted(set(new_funcs)-set(old_funcs)),fixtures=fixtures,
                source_snapshot=json.loads(source.stdout),test_snapshot=json.loads(tests.stdout),review_snapshot=json.loads(review.stdout))
baseline_source = command('baseline-source-snapshot', ['dev_sim','snapshot','babel','pyproject.toml','hatch_build.py','--project-root','.','--manifest','--json'],cwd=baseline_dir)
inspection['baseline_source_snapshot'] = json.loads(baseline_source.stdout)
(V/'snapshot-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2)+'\n')
env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONPATH']='.'
command('comparison-probes',['python3','-B',str(B/'case_snapshot/evaluation/verify.py')],env=env)
deps=V/'test-deps';deps.mkdir(exist_ok=True)
command('install-pytest',['python3','-m','pip','install','--target',str(deps),'pytest>=8,<10'])
env['PYTHONPATH']='.:'+str(deps)
command('message-regression',['python3','-m','pytest','-q','tests/messages/test_catalog.py','-k','test_message_'],env=env)
command('local-compile',['python3','-m','compileall','-q','babel'],env=env)
(V/'verification-commands.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(changed=changed,fixtures_unchanged=all(f['baseline_sha256']==f['candidate_sha256'] for f in fixtures),original_tests_preserved=inspection['original_tests_preserved'],source_snapshot=inspection['source_snapshot']['snapshot_id'],commands=[dict(label=r['label'],exit_code=r['exit_code']) for r in records]),ensure_ascii=False,indent=2))
