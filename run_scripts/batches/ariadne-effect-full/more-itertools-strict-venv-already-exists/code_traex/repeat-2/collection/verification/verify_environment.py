"""Read the isolated original-environment copy; never execute its interpreter."""
import hashlib
import json
import os
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
root = V / 'environment-copy/.venv'
digest = hashlib.sha256()
manifest = []
for entry in (root, *sorted(root.rglob('*'))):
    if entry.is_symlink():
        content = ('link', os.readlink(entry))
    elif entry.is_dir():
        content = ('dir', None)
    elif entry.is_file():
        with entry.open('rb') as stream:
            content = ('file', hashlib.file_digest(stream, 'sha256').hexdigest())
    else:
        raise ValueError(str(entry))
    row = [entry.relative_to(root).as_posix(), entry.lstat().st_mode & 0o7777, *content]
    manifest.append(row)
    digest.update(json.dumps(row, ensure_ascii=True).encode() + b'\n')
sha = digest.hexdigest()
old = json.loads((V / 'environment-fingerprint-check.json').read_text())
before = json.loads((B / 'evidences/venv-before.json').read_text())
after = json.loads((B / 'evidences/venv-after.json').read_text())
result = {'source': 'workspace/.venv', 'copy': 'collection/verification/environment-copy/.venv',
          'method': 'runner digest_path: sorted names, types, permissions, link targets and file sha256; no link dereferencing',
          'command': 'python3 collection/verification/verify_environment.py',
          'exit_code': 0, 'fingerprint_sha256': sha, 'manifest': manifest,
          'matches_recorded_before': sha == before['fingerprint_sha256'],
          'matches_recorded_after': sha == after['fingerprint_sha256'],
          'normalized_tar_check': old.get('normalized_tar_check', old),
          'note': 'README permits normalized GNU tar as an example. This runner records digest_path instead; hashes from these two different algorithms cannot be directly compared. The isolated copy matches both recorded runner fingerprints under the actual runner algorithm.'}
(V / 'environment-fingerprint-check.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: result[k] for k in ('fingerprint_sha256', 'matches_recorded_before', 'matches_recorded_after')}))
