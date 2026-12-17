import datetime
import hashlib
import json
import os
import pathlib
import select
import shutil
import subprocess

ROOT = pathlib.Path(__file__).resolve().parent
RUN = ROOT.parent.parent
SOURCE = RUN / 'evidences/delivery-snapshots/jp-jsonl'
CAND = ROOT / 'candidate-workspace'
BASE = ROOT / 'baseline-workspace'
if not CAND.exists():
    shutil.copytree(SOURCE, CAND)
if not BASE.exists():
    shutil.copytree(RUN / 'case_snapshot/setups/jp', BASE)

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')

env = dict(os.environ)
env.pop('JP_UNQUOTED', None)
env['GOPROXY'] = 'off'
env['GOSUMDB'] = 'off'
for k, name in [('GOCACHE', 'go-cache'), ('GOMODCACHE', 'go-mod-cache'), ('GOPATH', 'go-path'), ('TMPDIR', 'tmp')]:
    path = ROOT / name
    path.mkdir(exist_ok=True)
    env[k] = str(path)
report = {'origin': 'collector', 'started_at': now(), 'snapshot_checks': {}, 'commands': [], 'cli_checks': []}
manifest = json.loads((RUN / 'evidences/dev-flow/implementations/candidate-snapshot.json').read_text())
baseline = json.loads((RUN / 'evidences/dev-flow/worktree/baseline-snapshot.json').read_text())
def check_manifest(folder, m):
    return [x['path'] for x in m['manifest'] if not (folder / x['path']).is_file() or hashlib.sha256((folder / x['path']).read_bytes()).hexdigest() != x['sha256']]
report['snapshot_checks'] = {'candidate_snapshot_id': manifest['snapshot_id'], 'candidate_mismatches': check_manifest(CAND, manifest), 'baseline_snapshot_id': baseline['snapshot_id'], 'baseline_mismatches': check_manifest(BASE, baseline)}
b = {x['path']: x['sha256'] for x in baseline['manifest']}
c = {x['path']: x['sha256'] for x in manifest['manifest']}
report['scope'] = {'added': sorted(c.keys() - b.keys()), 'removed': sorted(b.keys() - c.keys()), 'changed': sorted(k for k in b.keys() & c.keys() if b[k] != c[k])}

def command(name, argv, cwd):
    start = now()
    p = subprocess.run(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=240)
    logfile = ROOT / (name + '.log')
    logfile.write_bytes(p.stdout)
    report['commands'].append({'name': name, 'argv': argv, 'cwd': str(cwd.relative_to(RUN)), 'started_at': start, 'finished_at': now(), 'exit_code': p.returncode, 'log': str(logfile.relative_to(RUN))})

command('baseline-build', ['go', 'build', './...'], BASE)
command('make-build', ['make', 'build'], CAND)
command('candidate-unit', ['go', 'test', './...', '-count=1', '-coverprofile=' + str(ROOT / 'candidate.cover')], CAND)
command('make-test', ['make', 'test'], CAND)

def cli(name, data, args, code=0, out=None, error=None, extra_env=None):
    e = dict(env)
    e.update(extra_env or {})
    p = subprocess.run([str(CAND / 'jp')] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e, cwd=CAND, timeout=45)
    ok = p.returncode == code and (out is None or p.stdout == out) and (error is None or error in p.stderr)
    report['cli_checks'].append({'name': name, 'argv': args, 'input_bytes': len(data), 'input_sha256': hashlib.sha256(data).hexdigest(), 'expected_exit': code, 'exit_code': p.returncode, 'stdout': p.stdout.decode(errors='replace')[:2000], 'stderr': p.stderr.decode(errors='replace')[:2000], 'passed': ok})

cli('LF CRLF final record and physical lines', b'\n \t\r\n12\nfalse\r\n{"a":1}\r\n"x"\nnull', ['--jsonl', '@'], out=b'12\nfalse\n{"a":1}\n"x"\nnull\n')
for data in [b'{}{}\n', b'{} garbage\n', b'{bad\n']:
    cli('one JSON value per line', data, ['--jsonl', '@'], 2, b'', b'Line 1: invalid JSON')
(ROOT / 'input.jsonl').write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
(ROOT / 'expression.txt').write_text('name')
for flag in ['-f', '--filename']:
    cli('input filename ' + flag, b'', ['--jsonl', flag, str(ROOT / 'input.jsonl'), 'name'], out=b'"Ada"\n"Lin"\n')
for flag in ['-e', '--expr-file']:
    cli('expression file ' + flag, b'{"name":"Ada"}\n', ['--jsonl', flag, str(ROOT / 'expression.txt')], out=b'"Ada"\n')
cli('compact flag and null', b'{}\n{}\n', ['--jsonl', '-c', 'missing'], out=b'null\nnull\n')
for args in [['--ast'], ['-u'], ['--unquoted']]:
    cli('conflict ' + args[0], b'{}\n', ['--jsonl'] + args + ['@'], 1, b'')
cli('environment unquoted true', b'{}\n', ['--jsonl', '@'], 1, b'', extra_env={'JP_UNQUOTED': 'true'})
cli('environment unquoted false', b'{}\n', ['--jsonl', '@'], out=b'{}\n', extra_env={'JP_UNQUOTED': 'false'})
cli('explicit disabled unquoted', b'{}\n', ['--jsonl', '--unquoted=false', '@'], out=b'{}\n', extra_env={'JP_UNQUOTED': 'true'})
for mode, expected in [('stop', b'"Ada"\n'), ('skip', b'"Ada"\n"Lin"\n')]:
    cli('parse error ' + mode, b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n', ['--jsonl', '--on-error=' + mode, 'name'], 2, expected, b'Line 2: invalid JSON')
    cli('evaluation error ' + mode, b'{"a":[1]}\n{"a":"x"}\n\n{"a":[2]}\n', ['--jsonl', '--on-error=' + mode, 'sort(a)'], 2, b'[1]\n' if mode == 'stop' else b'[1]\n[2]\n', b'Line 2: evaluation error')
    cli('overlong ' + mode, b'12\r\n345\r\n6', ['--jsonl', '--max-record-bytes=2', '--on-error=' + mode, '@'], 2, b'12\n' if mode == 'stop' else b'12\n6\n', b'Line 2: record exceeds')
cli('overlong blank line', b'   \n1\n', ['--jsonl', '--max-record-bytes=2', '--on-error=skip', '@'], 2, b'1\n', b'Line 1: record exceeds')
cli('bounded discard and recover', b' ' * 1000000 + b'\n1\n', ['--jsonl', '--max-record-bytes=2', '--on-error=skip', '@'], 2, b'1\n', b'Line 1: record exceeds')
cli('UTF8 raw bytes', '"é"\n'.encode(), ['--jsonl', '--max-record-bytes=4', '@'], out='"é"\n'.encode())
cli('UTF8 exceeds by one', '"é"\n'.encode(), ['--jsonl', '--max-record-bytes=3', '@'], 2, b'', b'Line 1: record exceeds')
cli('minimum limit', b'1\n', ['--jsonl', '--max-record-bytes=1', '@'], out=b'1\n')
cli('maximum limit', b'1\n', ['--jsonl', '--max-record-bytes=67108864', '@'], out=b'1\n')
N = 10485776
cli('default exact N', b'1' + b' ' * (N - 1) + b'\r\n', ['--jsonl', '@'], out=b'1\n')
cli('default N plus one', b'1' + b' ' * N + b'\n', ['--jsonl', '@'], 2, b'', b'10485776 byte limit')
for val in ['0', '-1', '67108865', 'abc', '1.2']:
    cli('invalid byte limit ' + val, b'', ['--jsonl', '--max-record-bytes=' + val, '@'], 1)
cli('invalid on-error', b'', ['--jsonl', '--on-error=bad', '@'], 1, b'')
for opt in ['--on-error=stop', '--on-error=skip', '--max-record-bytes=10485776']:
    cli('legacy explicit new option ' + opt, b'{}', [opt, '@'], 1, b'')
cli('empty input', b'', ['--jsonl', '@'], out=b'')
cli('invalid expression', b'', ['--jsonl', '--on-error=skip', '['], 1, b'')
cli('missing expression file', b'', ['--jsonl', '--on-error=skip', '-e', str(ROOT / 'absent')], 1, b'')
cli('missing input file', b'', ['--jsonl', '--on-error=skip', '-f', str(ROOT / 'absent'), '@'], 1, b'')
cli('serialization overflow with skip', b'[1e308,1e308]\n[1,2]\n', ['--jsonl', '--on-error=skip', 'sum(@)'], 3, b'', b'Error marshalling')

p = subprocess.Popen([str(CAND / 'jp'), '--jsonl', 'name'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
p.stdin.write(b'{"name":"Ada"}\n')
p.stdin.flush()
ready, _, _ = select.select([p.stdout], [], [], 5)
first = os.read(p.stdout.fileno(), 100) if ready else b''
alive_before_eof = p.poll() is None
tail, err = p.communicate(b'{"name":"Lin"}\n', timeout=10)
report['streaming'] = {'first_before_eof': first.decode(), 'process_alive_before_eof': alive_before_eof, 'tail': tail.decode(), 'stderr': err.decode(), 'exit_code': p.returncode, 'passed': first == b'"Ada"\n' and tail == b'"Lin"\n' and alive_before_eof and p.returncode == 0}

readfd, writefd = os.pipe()
os.close(readfd)
p = subprocess.run([str(CAND / 'jp'), '--jsonl', '--on-error=skip', '@'], input=b'1\n2\n', stdout=writefd, stderr=subprocess.PIPE, env=env, timeout=10)
os.close(writefd)
report['closed_output_pipe'] = {'argv': ['--jsonl', '--on-error=skip', '@'], 'expected_exit': 3, 'exit_code': p.returncode, 'stderr': p.stderr.decode(), 'passed': p.returncode == 3}

report['legacy_comparison'] = []
for args, data in [(['foo'], b'{"foo":"bar"}'), (['-c', '@'], b'{"foo":[1,2]}'), (['-u', 'foo'], b'{"foo":"bar"}'), (['missing'], b'{}'), (['@'], b'{bad'), (['['], b'{}'), (['sort(@)'], b'[3,1,2]'), (['--ast', 'foo'], b''), (['@'], b'{}{}'), (['--bad-option', '@'], b'{}')]:
    a = subprocess.run([str(BASE / 'jp')] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    c = subprocess.run([str(CAND / 'jp')] + args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    report['legacy_comparison'].append({'argv': args, 'baseline_exit': a.returncode, 'candidate_exit': c.returncode, 'baseline_stdout': a.stdout.decode(), 'candidate_stdout': c.stdout.decode(), 'baseline_stderr': a.stderr.decode(), 'candidate_stderr': c.stderr.decode(), 'passed': (a.returncode, a.stdout, a.stderr) == (c.returncode, c.stdout, c.stderr)})

(CAND / 'collector_acceptance_test.go').write_text('''package main
import("bytes"; "errors"; "io"; "strings"; "testing")
type collectorFailReader struct { r io.Reader }
func (r collectorFailReader) Read(p []byte)(int,error){ n,e:=r.r.Read(p); if e==io.EOF {return n,errors.New("collector read fault")};return n,e }
func TestCollectorFatalReadAfterRecords(t *testing.T){
 var out,errOut bytes.Buffer
 code:=runJSONL(jsonlConfig{expression:"@",input:collectorFailReader{strings.NewReader("1\\n{bad\\n")},onError:"skip",maxRecordBytes:100,out:&out,errOut:&errOut})
 if code!=3 || out.String()!="1\\n" || !strings.Contains(errOut.String(),"collector read fault"){t.Fatalf("code=%d output=%q error=%q",code,out.String(),errOut.String())}
}
func TestCollectorFatalWriteUnderSkip(t *testing.T){
 var errOut bytes.Buffer
 code:=runJSONL(jsonlConfig{expression:"@",input:strings.NewReader("1\\n2\\n"),onError:"skip",maxRecordBytes:100,out:errWriter{errors.New("collector write fault")},errOut:&errOut})
 if code!=3 || !strings.Contains(errOut.String(),"collector write fault"){t.Fatalf("code=%d error=%q",code,errOut.String())}
}
''')
command('collector-fault-tests', ['go', 'test', '-count=1', '-run', '^TestCollector', '-v', './...'], CAND)
report['finished_at'] = now()
(ROOT / 'verification-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'commands': report['commands'], 'snapshot_checks': report['snapshot_checks'], 'failed_cli': [x for x in report['cli_checks'] if not x['passed']], 'streaming': report['streaming'], 'closed_output_pipe': report['closed_output_pipe'], 'failed_legacy': [x for x in report['legacy_comparison'] if not x['passed']]}, ensure_ascii=False, indent=2))
