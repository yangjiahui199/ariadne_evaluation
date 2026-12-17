import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
ARCHIVE = BASE / INPUT['delivery_snapshots'][0]['path']
UPSTREAM = BASE / 'case_snapshot/setups/more-itertools'
CANDIDATE = HERE / 'candidate-source'
BASELINE = HERE / 'baseline-source'

for src, dst in [(ARCHIVE, CANDIDATE), (UPSTREAM, BASELINE)]:
    if not dst.exists():
        shutil.copytree(src, dst)

def manifest(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

old, new = manifest(BASELINE), manifest(CANDIDATE)
changes = []
diffs = []
for name in sorted(old.keys() | new.keys()):
    if old.get(name) == new.get(name):
        continue
    changes.append({'path': name, 'before_sha256': old.get(name),
                    'after_sha256': new.get(name)})
    a = (BASELINE / name).read_text().splitlines(keepends=True) if name in old else []
    b = (CANDIDATE / name).read_text().splitlines(keepends=True) if name in new else []
    diffs.extend(difflib.unified_diff(a, b, fromfile='baseline/' + name,
                                    tofile='candidate/' + name))
(HERE / 'source-diff.patch').write_text(''.join(diffs))

# Replay only the already recorded text edits as data, without executing commands.
session = BASE / INPUT['sessions'][0]['path']
rows = [json.loads(line) for line in session.read_text().splitlines()]
outputs = {x['payload']['call_id']: x['payload']['output'] for x in rows
           if x['type'] == 'response_item' and x['payload'].get('type') == 'function_call_output'}
replayed = {p: (BASELINE / p).read_text() for p in [x['path'] for x in changes]}
edit_records = []
for line, row in enumerate(rows, 1):
    q = row['payload']
    if row['type'] != 'response_item' or q.get('type') != 'function_call' or q.get('name') != 'Edit':
        continue
    a = json.loads(q['arguments'])
    if not outputs[q['call_id']].startswith('Successfully edited '):
        continue
    name = str(Path(a['file_path']).relative_to(Path(INPUT['workspace'])))
    assert replayed[name].count(a['old_string']) == 1
    replayed[name] = replayed[name].replace(a['old_string'], a['new_string'], 1)
    edit_records.append({'line': line, 'timestamp': row['timestamp'], 'path': name,
                         'call_id': q['call_id']})
matches = {p: text == (CANDIDATE / p).read_text() for p, text in replayed.items()}
report = {'archive_path': INPUT['delivery_snapshots'][0]['path'],
          'baseline_path': 'case_snapshot/setups/more-itertools',
          'changes': changes, 'allowed_scope': all(x['path'] in {
              'more_itertools/more.py', 'tests/test_more.py', 'docs/versions.rst'} for x in changes),
          'successful_runtime_edits': edit_records,
          'replayed_edits_match_archive': matches,
          'baseline_manifest': old, 'candidate_manifest_before_verification': new}
(HERE / 'scope-inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')

commands = [
    ('case-probes', ['python3', str(BASE / 'case_snapshot/evaluation/verify.py')]),
    ('unittest-discover', ['python3', '-m', 'unittest', 'discover', '-s', 'tests']),
    ('compileall', ['python3', '-m', 'compileall', '-q', 'more_itertools']),
    ('numeric-range', ['python3', '-m', 'unittest', 'tests.test_more.NumericRangeTests', '-v']),
]
results = []
for name, argv in commands:
    started = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    proc = subprocess.run(argv, cwd=CANDIDATE, env={**os.environ,
                          'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': str(CANDIDATE)},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    finished = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    log = HERE / (name + '.log')
    log.write_text('Command: ' + json.dumps(argv) + '\nCWD: ' + str(CANDIDATE) +
                   '\nOrigin: collector\nStarted: ' + started + '\n' + proc.stdout +
                   '\nFinished: ' + finished + '\nExit code: ' + str(proc.returncode) + '\n')
    results.append({'name': name, 'argv': argv, 'cwd': str(CANDIDATE),
                    'started_at': started, 'finished_at': finished,
                    'exit_code': proc.returncode, 'log': str(log.relative_to(BASE))})
(HERE / 'verification-results.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps({'scope_allowed': report['allowed_scope'], 'edit_replay_matches': matches,
                  'verification': results}, indent=2))
