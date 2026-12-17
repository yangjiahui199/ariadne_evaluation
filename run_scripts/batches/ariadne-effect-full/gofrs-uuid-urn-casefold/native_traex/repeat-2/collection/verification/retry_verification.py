import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
COPY = HERE / 'candidate-copy'
LOGS = HERE / 'logs'
INITIAL = LOGS / 'initial-download-attempt'
INITIAL.mkdir(exist_ok=False)
for name in ('unit-test.stdout', 'unit-test.stderr', 'build.stdout', 'build.stderr',
             'functional-test.stdout', 'functional-test.stderr', 'benchmark-probe.stdout',
             'benchmark-probe.stderr', 'verification-commands.json'):
    shutil.move(str(LOGS / name), str(INITIAL / name))
probe = COPY / 'zz_benchmark_probe_test.go'
assert probe.exists()
probe.unlink()
env = os.environ.copy()
toolchain = Path('/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64')
env.update(GOTOOLCHAIN='go1.25.0', GOCACHE=str(HERE / 'go-cache'),
           GOPATH=str(HERE / 'go-path'), PATH=str(toolchain / 'bin') + ':' + env['PATH'])

def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

commands = [('unit-test', ['go', 'test', '-count=1', './...']),
            ('build', ['go', 'build', './...']),
            ('functional-test', ['go', 'test', '-count=1', '-run', 'FromString|Unmarshal|Parse', '.']),
            ('benchmark-probe', ['go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'])]
results = []
for name, argv in commands:
    if name == 'benchmark-probe':
        shutil.copyfile(RUN / 'case_snapshot/evaluation/verify_test.go.txt', probe)
    record = {'name': name, 'argv': argv,
              'environment': {'GOTOOLCHAIN': 'go1.25.0', 'toolchain_bin': str(toolchain / 'bin')},
              'cwd': str(COPY.relative_to(RUN)), 'origin': 'collector', 'started_at': utc()}
    completed = subprocess.run(argv, cwd=COPY, env=env, capture_output=True, text=True)
    record.update(finished_at=utc(), exit_code=completed.returncode)
    if name == 'benchmark-probe':
        record['named_test_results'] = [line for line in completed.stdout.splitlines()
                                       if line.startswith(('=== RUN', '--- PASS', '--- FAIL', '--- SKIP'))]
    (LOGS / (name + '.stdout')).write_text(completed.stdout)
    (LOGS / (name + '.stderr')).write_text(completed.stderr)
    results.append(record)
    (LOGS / 'verification-commands.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')
    print(name, completed.returncode, completed.stdout, completed.stderr, flush=True)
