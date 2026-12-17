import difflib
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
inp = json.loads((B / 'collection/collect-input.json').read_text())
snap = B / inp['delivery_snapshots'][0]['path']
up = B / 'case_snapshot/setups/platformdirs'
review = json.loads((B / 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-snapshot.json').read_text())
baseline = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())
def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name != 'version.py'}
dh, uh = hashes(snap), hashes(up)
changed = sorted(p for p in dh.keys() & uh.keys() if dh[p] != uh[p])
rm = {e['path']: e['sha256'] for e in review['manifest'] if e['type'] == 'file'}
bm = {e['path']: e['sha256'] for e in baseline['manifest'] if e['type'] == 'file'}
report = {
    'snapshot_path': str(snap.relative_to(B)),
    'declared_source_snapshot': json.loads((B / 'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot'],
    'changed_files': changed, 'added_files': sorted(dh.keys() - uh.keys()), 'removed_files': sorted(uh.keys() - dh.keys()),
    'review_manifest_files': len(rm), 'baseline_manifest_files': len(bm),
    'delivery_review_mismatches': sorted(p for p,h in rm.items() if dh.get(p) != h),
    'upstream_baseline_mismatches': sorted(p for p,h in bm.items() if uh.get(p) != h),
    'unmanifested_delivery_files': sorted(dh.keys() - rm.keys()),
    'test_additions_only': None,
}
old = (up / 'tests/test_unix.py').read_text().splitlines()
new = (snap / 'tests/test_unix.py').read_text().splitlines()
report['test_additions_only'] = all(tag in ['equal', 'insert'] for tag, *_ in difflib.SequenceMatcher(a=old,b=new).get_opcodes())
diff = ''.join(''.join(difflib.unified_diff((up / p).read_text().splitlines(True),
    (snap / p).read_text().splitlines(True), fromfile='upstream/'+p, tofile='delivery/'+p)) for p in changed)
(V / 'delivery.diff').write_text(diff)
(V / 'snapshot-inspection.json').write_text(json.dumps(report, indent=2,ensure_ascii=False))
copy = V / 'delivery-copy'
if copy.exists():
    raise RuntimeError('verification copy already exists')
shutil.copytree(snap, copy)
probe = V / 'case-verify.py'
shutil.copyfile(B / 'case_snapshot/evaluation/verify.py', probe)
cmd = ['python3', str(probe)]
env = os.environ.copy()
env['PYTHONDONTWRITEBYTECODE'] = '1'
env['TMPDIR'] = str(V / 'tmp')
Path(env['TMPDIR']).mkdir(exist_ok=True)
start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
result = subprocess.run(cmd, cwd=copy, env=env, capture_output=True, text=True)
end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
(V / 'case-verify.stdout').write_text(result.stdout)
(V / 'case-verify.stderr').write_text(result.stderr)
(V / 'case-verify-command.json').write_text(json.dumps({'argv':cmd,'cwd':str(copy.relative_to(B)),
    'started_at':start,'finished_at':end,'exit_code':result.returncode,
    'probe_sha256':hashlib.sha256(probe.read_bytes()).hexdigest()},indent=2))
print(json.dumps(report,ensure_ascii=False))
print(result.stdout, result.stderr, 'EXIT', result.returncode)
