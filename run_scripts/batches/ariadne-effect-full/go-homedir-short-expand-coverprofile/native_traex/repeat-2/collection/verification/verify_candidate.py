import datetime
import difflib
import hashlib
import json
import pathlib
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
RUN = ROOT.parent.parent
SNAP = RUN / 'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile'
BASE = RUN / 'case_snapshot/setups/go-homedir'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def manifest(directory):
    return [{'path': str(p.relative_to(directory)), 'type': 'directory' if p.is_dir() else 'file',
             'sha256': None if p.is_dir() else sha(p)} for p in sorted(directory.rglob('*'))]

def snapshot(directory):
    entries = [{'path': name, 'type': 'file', 'sha256': sha(directory / name)}
               for name in ['homedir.go', 'homedir_test.go']]
    encoded = json.dumps(entries, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(('dev_sim.snapshot/v1\n' + encoded).encode()).hexdigest()

copy = ROOT / 'candidate-copy'
shutil.copytree(SNAP, copy)
# The archive omits the retained fixture. Reconstruct it only for the isolated
# test environment; this is not evidence that it existed in the delivery archive.
shutil.copytree(RUN / 'case_snapshot/setups/ci-fixtures', copy / 'ci-fixtures', dirs_exist_ok=True)
audit = {'snapshot_path': str(SNAP.relative_to(RUN)), 'archive_manifest': manifest(SNAP),
         'baseline_manifest': manifest(BASE), 'candidate_source_snapshot': snapshot(SNAP),
         'baseline_source_snapshot': snapshot(BASE),
         'fixture_reconstruction_source': 'case_snapshot/setups/ci-fixtures',
         'fixture_original_at_collection': manifest(RUN / 'workspace/ci-fixtures'),
         'fixture_case_reference': manifest(RUN / 'case_snapshot/setups/ci-fixtures'),
         'fixture_in_archive': manifest(SNAP / 'ci-fixtures')}
diffs = []
for name in ['homedir.go', 'homedir_test.go', 'LICENSE', 'README.md']:
    diffs.extend(difflib.unified_diff((BASE / name).read_text().splitlines(True),
                                    (SNAP / name).read_text().splitlines(True),
                                    fromfile='baseline/' + name, tofile='candidate/' + name))
(ROOT / 'source-diff.txt').write_text(''.join(diffs))

def command(label, argv, cwd):
    start = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True)
    end = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    log = {'command': argv, 'cwd': str(cwd.relative_to(RUN)), 'started_at': start,
           'finished_at': end, 'exit_code': result.returncode,
           'stdout': result.stdout, 'stderr': result.stderr, 'origin': 'collector'}
    (ROOT / (label + '.json')).write_text(json.dumps(log, ensure_ascii=False, indent=2) + '\n')
    (ROOT / (label + '.log')).write_text('COMMAND: ' + ' '.join(argv) + '\nEXIT: ' +
        str(result.returncode) + '\nSTDOUT:\n' + result.stdout + '\nSTDERR:\n' + result.stderr)
    print(label, result.returncode, result.stdout.strip(), result.stderr.strip())
    return result

command('full-coverage', ['env', 'GO111MODULE=off', 'go', 'test', '-count=1',
                         '-coverprofile=' + str(ROOT / 'collector-coverage.out'), '.'], copy)
command('local-build', ['env', 'GO111MODULE=off', 'go', 'build', '.'], copy)
command('expand-regression', ['env', 'GO111MODULE=off', 'go', 'test', '-count=1', '-run', 'TestExpand', '.'], copy)
probe = ROOT / 'probe-copy'
shutil.copytree(copy, probe)
shutil.copyfile(RUN / 'case_snapshot/evaluation/verify_test.go.txt', probe / 'zz_benchmark_probe_test.go')
command('benchmark-probes', ['env', 'GO111MODULE=off', 'go', 'test', '-count=1', '-v', '-run', '^TestBenchmark', '.'], probe)
audit['fixture_after_verification'] = manifest(copy / 'ci-fixtures')
(ROOT / 'snapshot-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print('candidate snapshot:', audit['candidate_source_snapshot'])
print('baseline snapshot:', audit['baseline_source_snapshot'])
