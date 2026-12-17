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

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
BASE = RUN / 'case_snapshot/setups/packaging'
ARCHIVE = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'candidate-workspace'
shutil.copytree(ARCHIVE, COPY, symlinks=True)
TOOLS = json.loads((HERE / 'session-tools.json').read_text())

def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts}

before, after = inventory(BASE), inventory(ARCHIVE)
changed = [p for p in sorted(before.keys() | after.keys()) if before.get(p) != after.get(p)]
replayed = {}
edits = []
for item in TOOLS:
    if item.get('name') != 'Edit':
        continue
    a = json.loads(item['arguments'])
    rel = a['file_path'].split('/workspace/', 1)[1]
    text = replayed.get(rel, (BASE / rel).read_text())
    count = text.count(a['old_string'])
    if count != 1:
        raise ValueError((rel, count))
    replayed[rel] = text.replace(a['old_string'], a['new_string'], 1)
    edits.append({'session_line': item['line'], 'time': item['time'], 'path': rel,
                  'old_match_count': count})
for rel in changed:
    old = (BASE / rel).read_text() if rel in before else ''
    new = (ARCHIVE / rel).read_text() if rel in after else ''
    with (HERE / 'candidate-diff.txt').open('a') as f:
        f.writelines(difflib.unified_diff(old.splitlines(True), new.splitlines(True),
                                       fromfile='baseline/'+rel, tofile='candidate/'+rel))
report = {'archive_path': str(ARCHIVE.relative_to(RUN)),
          'baseline_path': str(BASE.relative_to(RUN)), 'changed_files': changed,
          'baseline_file_count': len(before), 'candidate_file_count': len(after),
          'changes_match_logged_edits': {rel: (ARCHIVE / rel).read_text() == replayed.get(rel)
                                       for rel in changed},
          'edits': edits, 'candidate_file_sha256': after,
          'copy_matches_archive': inventory(COPY) == after}
(HERE / 'snapshot-inspection.json').write_text(json.dumps(report, indent=2) + '\n')

def now():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')

commands = [
    ('case-probe', [sys.executable, str(RUN/'case_snapshot/evaluation/verify.py')]),
    ('requirements', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py']),
    ('compileall', [sys.executable, '-m', 'compileall', '-q', 'src/packaging']),
    ('regression', [sys.executable, '-m', 'pytest', '-q', 'tests/test_requirements.py',
                    'tests/test_markers.py']),
]
results = []
env = dict(os.environ, PYTHONPATH=str(COPY/'src'), PYTHONDONTWRITEBYTECODE='1',
           PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
for name, argv in commands:
    started = now()
    r = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True)
    log = HERE / (name + '.log')
    log.write_text(json.dumps({'argv': argv, 'cwd': str(COPY), 'started_at': started,
                               'finished_at': now(), 'returncode': r.returncode,
                               'env': {k: env[k] for k in ('PYTHONPATH',
                                       'PYTHONDONTWRITEBYTECODE',
                                       'PYTEST_DISABLE_PLUGIN_AUTOLOAD')}}, ensure_ascii=False)
                   + '\nSTDOUT\n' + r.stdout + '\nSTDERR\n' + r.stderr)
    results.append({'name': name, 'exit_code': r.returncode, 'log': str(log.relative_to(RUN))})
    print(name, 'exit', r.returncode, (r.stdout+r.stderr)[-800:], flush=True)
(HERE / 'verification-results.json').write_text(json.dumps(results, indent=2) + '\n')
