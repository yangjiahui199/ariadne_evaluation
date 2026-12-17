import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone

verification = Path(__file__).resolve().parent
entry = json.loads((verification.parent / 'collect-input.json').read_text())
run = Path(entry['run_dir'])
original = run / entry['delivery_snapshots'][0]['path']
baseline = Path(entry['case_root']) / 'setups/platformdirs'
candidate = verification / 'candidate-workspace'
assert not candidate.exists(), 'Do not overwrite an existing verification workspace'
shutil.copytree(original, candidate, symlinks=True)

def inventory(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}

before = inventory(original)
base_files = inventory(baseline)
changed = sorted(k for k in before.keys() | base_files.keys() if before.get(k) != base_files.get(k))
report = {'origin': 'collector', 'original_snapshot': str(original.relative_to(run)),
          'copy': str(candidate.relative_to(run)), 'copy_matches_original': inventory(candidate) == before,
          'changed_files': changed, 'source_file_sha256': before,
          'scope_allowed': all(p in ['src/platformdirs/unix.py', 'tests/test_unix.py'] or p.startswith('docs/changelog') for p in changed)}
(verification / 'scope-inspection.json').write_text(json.dumps(report, indent=2) + '\n')
diff = []
for name in changed:
    a, b = baseline / name, original / name
    diff.extend(difflib.unified_diff(a.read_text().splitlines(True) if a.exists() else [],
                                   b.read_text().splitlines(True) if b.exists() else [],
                                   fromfile='baseline/' + name, tofile='candidate/' + name))
(verification / 'candidate.diff').write_text(''.join(diff))

def execute(label, argv):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=candidate, capture_output=True, text=True,
                            env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    end = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    record = {'origin': 'collector', 'argv': argv, 'cwd': str(candidate.relative_to(run)),
              'started_at': start, 'finished_at': end, 'exit_code': result.returncode,
              'stdout': result.stdout, 'stderr': result.stderr}
    (verification / (label + '.json')).write_text(json.dumps(record, indent=2) + '\n')
    (verification / (label + '.log')).write_text('COMMAND: ' + repr(argv) + '\n' + result.stdout + result.stderr + '\nEXIT_CODE=' + str(result.returncode) + '\n')
    print(label, result.returncode, result.stdout, result.stderr)
    return record

# Snapshot is a local read-only computation. This does not query or create platform tasks.
execute('snapshot-link', ['dev_sim', 'snapshot', 'src', 'tests', '--project-root', str(candidate),
                          '--exclude', 'src/platformdirs/version.py', '--json'])
execute('case-probe', ['python3', str(Path(entry['case_root']) / 'evaluation/verify.py')])
assert inventory(original) == before, 'Original archived snapshot changed during verification'
(verification / 'original-readonly-check.json').write_text(json.dumps({'origin': 'collector', 'unchanged': True,
                                                                      'checked_files': len(before)}, indent=2) + '\n')
