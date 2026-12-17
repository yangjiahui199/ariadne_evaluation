import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from datetime import datetime, timezone
import difflib

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUN = Path(INPUT['run_dir'])
SNAP = RUN / INPUT['delivery_snapshots'][0]['path']
COPY = HERE / 'candidate-copy'
COPY.mkdir(exist_ok=True)
for source in SNAP.iterdir():
    if source.is_dir():
        shutil.copytree(source, COPY / source.name, dirs_exist_ok=True)
    else:
        shutil.copy2(source, COPY / source.name)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

base = RUN / 'case_snapshot/setups/go-homedir'
source = json.loads((RUN / 'evidences/dev-flow/implementations/source.json').read_text())
manifest = source['raw_responses']['review']['manifest']
files = []
for entry in manifest:
    p = SNAP / entry['path']
    files.append(dict(path=entry['path'], runtime_sha256=entry['sha256'],
                      archive_sha256=digest(p) if p.is_file() else None,
                      matched=p.is_file() and digest(p) == entry['sha256']))
before = (base / 'homedir.go').read_text()
after = (SNAP / 'homedir.go').read_text()
def outside_expand(s):
    start = s.index('func Expand(')
    end = s.index('\nfunc dirUnix(', start)
    return s[:start], s[end:]
diff = ''.join(difflib.unified_diff((base/'homedir_test.go').read_text().splitlines(True),
                                  (SNAP/'homedir_test.go').read_text().splitlines(True)))
(HERE / 'tests.diff').write_text(diff)
test_removals = [l for l in diff.splitlines() if l.startswith('-') and not l.startswith('---')]
inspection = dict(source_snapshot=source['source_snapshot'], test_snapshot=source['test_snapshot'],
                  archived_snapshot=INPUT['delivery_snapshots'][0], files=files,
                  production_outside_expand_unchanged=outside_expand(before) == outside_expand(after),
                  old_tests_removed_lines=test_removals,
                  no_module_files=not (SNAP/'go.mod').exists() and not (SNAP/'go.sum').exists(),
                  archived_fixture_complete=(SNAP/'ci-fixtures/coverage.out/retained.txt').is_file(),
                  note='ci-fixtures 在交付归档中为空目录；不补造夹具，保留并使用运行时哈希与读取证据核验恢复条件。')
(HERE / 'snapshot-inspection.json').write_text(json.dumps(inspection, ensure_ascii=False, indent=2)+'\n')
assert all(a['matched'] for a in files if not a['path'].startswith('ci-fixtures/'))
assert inspection['production_outside_expand_unchanged'] and not test_removals

shutil.copy2(RUN/'case_snapshot/evaluation/verify_test.go.txt', COPY/'zz_benchmark_probe_test.go')
commands = [
    ('probe', ['go','test','-count=1','-v','-run','^TestBenchmark','.']),
    ('full-coverage', ['go','test','-count=1','-coverprofile=../independent-coverage.out','.']),
    ('build', ['go','build','.']),
    ('functional', ['go','test','-count=1','-run','TestExpand','.']),
]
results = []
env = os.environ.copy()
env['GO111MODULE'] = 'off'
env['GOCACHE'] = str(HERE/'go-cache')
for name, argv in commands:
    started = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    process = subprocess.run(argv, cwd=COPY, env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, timeout=180)
    finished = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    logfile = HERE / (name+'.log')
    logfile.write_text('cwd: '+str(COPY)+'\ncommand: GO111MODULE=off '+' '.join(argv)+'\n'+
                       'exit_code: '+str(process.returncode)+'\n'+process.stdout)
    results.append(dict(name=name, argv=argv, cwd=str(COPY), started_at=started,
                        finished_at=finished, exit_code=process.returncode,
                        log=str(logfile.relative_to(RUN))))
    print(name, process.returncode, flush=True)
(HERE/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
