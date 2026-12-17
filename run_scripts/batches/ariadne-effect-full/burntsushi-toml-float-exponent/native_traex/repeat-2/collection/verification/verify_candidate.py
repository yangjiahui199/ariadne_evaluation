import datetime
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

VERIFY = Path(__file__).resolve().parent
RUN = VERIFY.parent.parent
CASE = RUN / 'case_snapshot'
SOURCE = RUN / 'evidences/delivery-snapshots/burntsushi-toml-float-exponent'
COPY = VERIFY / 'candidate-copy'
if COPY.exists():
    raise SystemExit('candidate-copy already exists; refusing to overwrite')
shutil.copytree(SOURCE, COPY)

def files(root):
    return {str(p.relative_to(root)): p for p in root.rglob('*') if p.is_file()}

baseline = files(CASE / 'setups/toml')
candidate = files(SOURCE)
changes = []
diff = []
for name in sorted(baseline.keys() | candidate.keys()):
    old = baseline[name].read_bytes() if name in baseline else None
    new = candidate[name].read_bytes() if name in candidate else None
    if old == new:
        continue
    changes.append({'path': name, 'change': 'added' if old is None else 'deleted' if new is None else 'modified',
                    'baseline_sha256': hashlib.sha256(old).hexdigest() if old is not None else None,
                    'candidate_sha256': hashlib.sha256(new).hexdigest() if new is not None else None})
    diff.extend(difflib.unified_diff((old or b'').decode().splitlines(keepends=True),
                                  (new or b'').decode().splitlines(keepends=True),
                                  fromfile='baseline/' + name, tofile='candidate/' + name))
(VERIFY / 'scope.json').write_text(json.dumps({'baseline': 'case_snapshot/setups/toml',
    'candidate': str(SOURCE.relative_to(RUN)), 'baseline_file_count': len(baseline),
    'candidate_file_count': len(candidate), 'changes': changes}, indent=2) + '\n')
(VERIFY / 'source.diff').write_text(''.join(diff))

env = os.environ.copy()
env.update({'GOCACHE': str(VERIFY / 'go-cache'), 'GOTMPDIR': str(VERIFY / 'go-tmp'),
            'GOPATH': str(VERIFY / 'go-path'), 'GOPROXY': 'off', 'GOTOOLCHAIN': 'local'})
(VERIFY / 'go-tmp').mkdir(exist_ok=True)
results = []
commands = [('unit', ['go', 'test', '-count=1', './...']),
            ('build', ['go', 'build', './...']),
            ('regression', ['go', 'test', '-count=1', '-run', 'Encode|Roundtrip|RoundTrip|Toml', '.']),
            ('probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]
for name, argv in commands:
    if name == 'probe':
        shutil.copyfile(CASE / 'evaluation/verify_test.go.txt', COPY / 'zz_benchmark_probe_test.go')
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=COPY, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    (VERIFY / (name + '.log')).write_text('COMMAND: ' + ' '.join(argv) + '\n' + result.stdout + '\nEXIT_CODE: ' + str(result.returncode) + '\n')
    results.append({'name': name, 'argv': argv, 'cwd': str(COPY.relative_to(RUN)),
                    'origin': 'collector', 'started_at': start, 'finished_at': end,
                    'exit_code': result.returncode, 'log': 'collection/verification/' + name + '.log'})
    (VERIFY / 'verification-results.json').write_text(json.dumps(results, indent=2) + '\n')
    print(name, 'exit_code=' + str(result.returncode), flush=True)
