import datetime as dt
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from inspect_evidence import BASE, INDEX, raw, output

HERE = Path(__file__).resolve().parent
SNAP = BASE / 'evidences/delivery-snapshots/humanize-distant-time'
BASELINE = BASE / 'case_snapshot/setups/humanize'
COPY = HERE / 'delivery-copy'
if not COPY.exists():
    shutil.copytree(SNAP, COPY)

def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

a, b = inventory(BASELINE), inventory(SNAP)
changed = [p for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p)]
diff = ''
for p in changed:
    if p in a and p in b:
        diff += ''.join(difflib.unified_diff((BASELINE/p).read_text().splitlines(True),
                                          (SNAP/p).read_text().splitlines(True),
                                          fromfile='baseline/'+p, tofile='delivery/'+p))
(HERE / 'delivery.diff').write_text(diff)
reconstructed = {}
for rel in ['src/humanize/time.py', 'tests/test_time.py']:
    s = (BASELINE/rel).read_text()
    applied = []
    for i in [10, 11, 21]:
        ref = INDEX[i]['evidence']['submitted_at'][0]
        p = raw(ref['path'], ref['line'])['payload']
        args = json.loads(p['arguments'])
        if args['file_path'].endswith('/'+rel):
            assert s.count(args['old_string']) == 1
            s = s.replace(args['old_string'], args['new_string'], 1)
            applied.append({'path':ref['path'], 'line':ref['line'], 'call_id':p['call_id']})
    reconstructed[rel] = {'matches_archived_delivery':s == (SNAP/rel).read_text(),
                          'edits':applied, 'sha256':b[rel]}
added_tests = (SNAP/'tests/test_time.py').read_text()[len((BASELINE/'tests/test_time.py').read_text()):]
scope = {'baseline':str(BASELINE.relative_to(BASE)), 'delivery':str(SNAP.relative_to(BASE)),
         'changed_files':changed, 'baseline_file_count':len(a), 'delivery_file_count':len(b),
         'generated_metadata_files':[p for p in changed if p == 'src/humanize/_version.py'],
         'effective_source_changes':[p for p in changed if p != 'src/humanize/_version.py'],
         'allowed_changes_only':[p for p in changed if p != 'src/humanize/_version.py'] == ['src/humanize/time.py', 'tests/test_time.py'],
         'original_tests_preserved':(SNAP/'tests/test_time.py').read_text().startswith((BASELINE/'tests/test_time.py').read_text()),
         'added_test_lines':len(added_tests.splitlines()), 'reconstructed_from_original_edits':reconstructed,
         'baseline_hashes':a, 'delivery_hashes':b,
         'note':'Comparison and reconstruction are independent inspection, not runtime CI. Archive includes generated _version.py metadata permitted by the user; runtime snapshot response excludes it and git status omits it. No archive fingerprint is treated as a runtime snapshot declaration.'}
(HERE / 'scope-inspection.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2)+'\n')
if '--inspection-only' in sys.argv:
    print(json.dumps({'scope_passed':scope['allowed_changes_only'] and scope['original_tests_preserved'],
                      'changed_files':changed,'generated_metadata':scope['generated_metadata_files']}))
    sys.exit(0)

commands = [
    ('probe', [sys.executable, str(BASE/'case_snapshot/evaluation/verify.py')]),
    ('unit-test', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py']),
    ('compileall', [sys.executable, '-m', 'compileall', '-q', 'src/humanize']),
    ('functional-test', [sys.executable, '-m', 'pytest', '-q', 'tests/test_time.py', 'tests/test_number.py']),
]
records = []
for name, cmd in commands:
    if name == 'unit-test' and not (COPY/'src/humanize/_version.py').exists():
        (COPY/'src/humanize/_version.py').write_text('__version__ = "0.0.0"\n')
    env = dict(os.environ, PYTHONPATH=str(COPY/'src'), PYTHONDONTWRITEBYTECODE='1')
    start = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(cmd, cwd=COPY, env=env, text=True, capture_output=True)
    end = dt.datetime.now(dt.timezone.utc).isoformat().replace('+00:00','Z')
    log = HERE/(name+'.log')
    log.write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(COPY)+'\nPYTHONPATH: '+env['PYTHONPATH']+
                   '\nexit_code: '+str(p.returncode)+'\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr)
    records.append({'name':name,'argv':cmd,'cwd':str(COPY.relative_to(BASE)),
                    'started_at':start,'finished_at':end,'exit_code':p.returncode,
                    'log':str(log.relative_to(BASE)),
                    'origin':'collector','source_snapshot':'dacff2ff1f349e491c6d7379df7341cb7d6d912ddbc76f8fd69d876771b50418'})
(HERE/'independent-verification.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'scope_passed':scope['allowed_changes_only'] and scope['original_tests_preserved'],
                  'reconstruction_matches':all(x['matches_archived_delivery'] for x in reconstructed.values()),
                  'verification':[(x['name'],x['exit_code']) for x in records]},ensure_ascii=False))
