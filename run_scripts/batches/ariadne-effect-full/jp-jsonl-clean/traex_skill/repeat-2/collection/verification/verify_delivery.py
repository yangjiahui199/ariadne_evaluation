import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import time

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
SNAP = RUN / 'evidences/delivery-snapshots/jp-jsonl'
CASE = RUN / 'case_snapshot/setups/jp'
COPY = HERE / 'delivery-copy'
BASE = HERE / 'baseline-copy'
for src, dst in [(SNAP, COPY), (CASE, BASE)]:
    if not dst.exists():
        shutil.copytree(src, dst)

def hashes(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and p.relative_to(root).parts[0] != 'jp'}

session = next((RUN / 'evidences/trae/sessions').rglob('*.jsonl'))
events = [json.loads(s) for s in session.read_text().splitlines()]
outputs = {e['payload'].get('call_id'): e['payload'].get('output', '') for e in events
           if e.get('payload', {}).get('type') == 'function_call_output'}
def embedded_objects(s):
    dec = json.JSONDecoder()
    for pos, c in enumerate(s):
        if c == '{':
            try:
                v, end = dec.raw_decode(s[pos:])
                if isinstance(v, dict) and 'manifest' in v:
                    yield v
            except ValueError:
                pass

original = list(embedded_objects(outputs['call_h8z2pui0i8x6uosnptrevzcg']))[0]
changed = list(embedded_objects(outputs['call_ddmbyyyuu2v7i9pftckplci5']))[0]
base_hash = hashes(CASE)
snap_hash = hashes(SNAP)
expected = {x['path']: x['sha256'] for x in original['manifest']}
baseline_matches = expected == base_hash
expected.update({x['path']: x['sha256'] for x in changed['manifest']})
identity_matches = expected == snap_hash
scope = {
    'runtime_source_snapshot': 'a11cfd7f53f814353976f72f7b7ba018f2e88cf59154d96e593db19ab39743bc',
    'baseline_matches_runtime_manifest': baseline_matches,
    'delivery_matches_runtime_manifest_and_unchanged_baseline': identity_matches,
    'changed': sorted(k for k in base_hash.keys() & snap_hash.keys() if base_hash[k] != snap_hash[k]),
    'added': sorted(snap_hash.keys() - base_hash.keys()),
    'removed': sorted(base_hash.keys() - snap_hash.keys()),
    'snapshot_file_hashes': snap_hash,
    'runtime_manifest_evidence': {'baseline': 'session line 195', 'candidate': 'session line 521'},
    'excluded': ['jp (generated local executable, excluded by runtime candidate snapshot)'],
}
(HERE / 'snapshot-inspection.json').write_text(json.dumps(scope, indent=2))

env = dict(os.environ)
env.pop('JP_UNQUOTED', None)
env.update({'GOCACHE': str(HERE / 'go-cache'), 'GOTMPDIR': str(HERE / 'go-tmp'), 'TMPDIR': str(HERE / 'tmp')})
for k in ['GOCACHE', 'GOTMPDIR', 'TMPDIR']:
    Path(env[k]).mkdir(exist_ok=True)

build_results = []
for cwd, command, logfile in [
    (COPY, ['make', 'build'], 'make-build.log'),
    (COPY, ['go', 'test', '-count=1', '-v', '-coverprofile=' + str(HERE / 'coverage.out'), './...'], 'unit-test.log'),
    (COPY, ['go', 'tool', 'cover', '-func=' + str(HERE / 'coverage.out')], 'coverage-func.log'),
    (COPY, ['make', 'test'], 'make-test.log'),
    (BASE, ['make', 'build'], 'baseline-build.log'),
    (BASE, ['make', 'test'], 'baseline-test.log'),
]:
    start = time.time()
    proc = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    (HERE / logfile).write_bytes(('command: ' + repr(command) + '\nexit_code: ' + str(proc.returncode) + '\n').encode() + proc.stdout)
    build_results.append({'command': command, 'cwd': str(cwd.relative_to(RUN)), 'exit_code': proc.returncode, 'elapsed_seconds': time.time() - start, 'log': 'collection/verification/' + logfile})
(HERE / 'build-results.json').write_text(json.dumps(build_results, indent=2))

checks = []
def check(group, name, data, args, code, out=None, err_contains=None, extra_env=None, stdout_file=None):
    use_env = dict(env)
    use_env.update(extra_env or {})
    handle = open(stdout_file, 'wb') if stdout_file else subprocess.PIPE
    try:
        p = subprocess.run([str(COPY / 'jp')] + args, input=data, stdout=handle,
                           stderr=subprocess.PIPE, env=use_env, timeout=15)
    finally:
        if stdout_file:
            handle.close()
    actual = p.stdout or b''
    ok = p.returncode == code and (out is None or actual == out) and (err_contains is None or err_contains.encode() in p.stderr)
    checks.append({'group': group, 'name': name, 'args': args, 'input_bytes': len(data),
                   'expected_exit': code, 'actual_exit': p.returncode, 'expected_stdout': None if out is None else out.decode(),
                   'stdout': actual[:1000].decode(errors='replace'), 'stderr': p.stderr[:1000].decode(errors='replace'),
                   'expected_stderr_contains': err_contains, 'passed': ok, 'extra_env': extra_env})

for args in [[], ['-c']]:
    check('input_and_framing', 'all JSON types LF CRLF and final unterminated', b'  \n\t\r\n{}\n[]\r\n"x"\ntrue\nfalse\nnull\n12', ['--jsonl'] + args + ['@'], 0, b'{}\n[]\n"x"\ntrue\nfalse\nnull\n12\n')
for data in [b'{}{}', b'{} trash', b'1 2']:
    check('input_and_framing', 'reject extra JSON or garbage', data, ['--jsonl', '@'], 2, b'', 'line 1: parse error')
(HERE / 'input.jsonl').write_bytes(b'{"a":1}\r\n{"a":2}')
(HERE / 'expr.txt').write_text('a')
for flag in ['-f', '--filename']:
    check('input_and_framing', 'filename alias ' + flag, b'', ['--jsonl', flag, str(HERE / 'input.jsonl'), 'a'], 0, b'1\n2\n')
for flag in ['-e', '--expr-file']:
    check('expressions_and_streaming', 'expression file alias ' + flag, b'{"a":1}\n{"a":2}', ['--jsonl', flag, str(HERE / 'expr.txt')], 0, b'1\n2\n')
p = subprocess.Popen([str(COPY / 'jp'), '--jsonl', 'a'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
p.stdin.write(b'{"a":1}\n'); p.stdin.flush()
ready, _, _ = select.select([p.stdout], [], [], 3)
first = p.stdout.readline() if ready else b''
open_before_eof = p.poll() is None
p.stdin.write(b'{"a":2}\n'); p.stdin.close()
rest = p.stdout.read(); stderr = p.stderr.read(); rc = p.wait(timeout=3)
checks.append({'group': 'expressions_and_streaming', 'name': 'result with stdin still open', 'first_stdout': first.decode(), 'stdin_open_when_first_received': open_before_eof, 'rest_stdout': rest.decode(), 'stderr': stderr.decode(), 'actual_exit': rc, 'passed': first == b'1\n' and rest == b'2\n' and open_before_eof and rc == 0})
check('output_format_and_flags', 'ordered compact output including null', b'{"a":{"x":1,"y":[2,3]}}\n{}', ['--jsonl', '-c', 'a'], 0, b'{"x":1,"y":[2,3]}\nnull\n')
for flag in ['--ast', '-u', '--unquoted']:
    check('output_format_and_flags', 'reject conflict ' + flag, b'{}', ['--jsonl', flag, '@'], 1, b'', 'cannot be combined')
check('output_format_and_flags', 'reject enabled environment unquoted', b'{}', ['--jsonl', '@'], 1, b'', 'cannot be combined', {'JP_UNQUOTED': 'true'})
check('output_format_and_flags', 'allow disabled environment unquoted', b'{}', ['--jsonl', '@'], 0, b'{}\n', extra_env={'JP_UNQUOTED': 'false'})
for mode, out in [('stop', b'"Ada"\n'), ('skip', b'"Ada"\n"Lin"\n')]:
    check('record_errors', 'bad JSON physical line ' + mode, b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}', ['--jsonl', '--on-error='+mode, 'name'], 2, out, 'line 2: parse error')
for mode, out in [('stop', b'12\n'), ('skip', b'12\n6\n')]:
    check('record_errors', 'overlong line ' + mode, b'12\r\n345\r\n6', ['--jsonl', '--on-error='+mode, '--max-record-bytes=2', '@'], 2, out, 'line 2: record too long')
for mode, out in [('stop', b'2\n'), ('skip', b'2\n3\n')]:
    check('record_errors', 'evaluation failure ' + mode, b'[1,2]\ntrue\n"abc"', ['--jsonl', '--on-error='+mode, 'length(@)'], 2, out, 'line 2: evaluation error')
for n in [1, 2, 4095, 4096, 8191, 8192, 10485776]:
    record = b'0' if n == 1 else b'"' + b'x'*(n-2) + b'"'
    for terminator in [b'\n', b'\r\n', b'']:
        check('byte_limit', 'exact N=%d terminator=%r' % (n, terminator), record + terminator,
              ['--jsonl', '--max-record-bytes='+str(n), 'type(@)'], 0, b'"number"\n' if n == 1 else b'"string"\n')
    check('byte_limit', 'N+1=%d' % (n+1), record + b' ' + b'\n0\n', ['--jsonl', '--on-error=skip', '--max-record-bytes='+str(n), 'type(@)'], 2, b'"number"\n', 'line 1: record too long')
for n in [10485776, 10485777]:
    record = b'"' + b'x'*(n-2) + b'"'
    check('byte_limit', 'default boundary bytes=%d' % n, record+b'\n', ['--jsonl', 'type(@)'], 0 if n == 10485776 else 2, b'"string"\n' if n == 10485776 else b'', None if n == 10485776 else 'record too long')
check('byte_limit', 'raw UTF8 bytes', '"é"\n0'.encode(), ['--jsonl', '--on-error=skip', '--max-record-bytes=3', '@'], 2, b'0\n', 'line 1: record too long')
check('byte_limit', 'long whitespace discarded before blank check and recovery', b' '*200000 + b'\r\n1\n', ['--jsonl', '--on-error=skip', '--max-record-bytes=2', '@'], 2, b'1\n', 'line 1: record too long')
for arg in ['0', '-1', '67108865', 'abc', '1.5']:
    check('fatal_errors', 'invalid length '+arg, b'{}', ['--jsonl', '--max-record-bytes='+arg, '@'], 1)
check('byte_limit', 'upper valid limit', b'1', ['--jsonl', '--max-record-bytes=67108864', '@'], 0, b'1\n')
for args in [['--jsonl', '--on-error=bogus', '@'], ['--jsonl', '--unknown', '@'], ['--jsonl', '--max-record-bytes'], ['--jsonl'], ['--jsonl', 'a['], ['--jsonl', '-e', str(HERE/'missing-expr')], ['--jsonl', '-f', str(HERE/'missing-input'), '@'], ['--on-error=stop', '@'], ['--max-record-bytes=10', '@']]:
    check('fatal_errors', 'option or expression or file error '+repr(args), b'{}', args, 1)
check('fatal_errors', 'empty input', b'', ['--jsonl', '@'], 0, b'')
check('fatal_errors', 'skip input stream read failure', b'', ['--jsonl', '--on-error=skip', '-f', str(HERE), '@'], 3, b'', 'Error reading input')
check('fatal_errors', 'skip output stream write failure', b'1\n2\n', ['--jsonl', '--on-error=skip', '@'], 3, err_contains='Error writing output', stdout_file='/dev/full')
check('fatal_errors', 'skip result serialization failure', b'[1e308,1e308]\n[1,2]', ['--jsonl', '--on-error=skip', 'sum(@)'], 3, b'', 'Error marshalling result')
for data, args in [(b'{"a":1}', ['a']), (b'{"a":[1,2]}', ['-c','a']), (b'{"a":"x"}', ['-u','a']), (b'{}', ['missing']), (b'{}{}', ['@']), (b'bad', ['@']), (b'{}',['--ast','@']), (b'{}',['a[']), (b'[3,1,2]',['sort(@)']), (b'{}', [])]:
    a = subprocess.run([str(COPY/'jp')]+args, input=data, capture_output=True, env=env)
    b = subprocess.run([str(BASE/'jp')]+args, input=data, capture_output=True, env=env)
    checks.append({'group':'legacy_compatibility','name':repr(args),'candidate_exit':a.returncode,'baseline_exit':b.returncode,'candidate_stdout':a.stdout.decode(),'baseline_stdout':b.stdout.decode(),'candidate_stderr':a.stderr.decode(),'baseline_stderr':b.stderr.decode(),'passed':(a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr)})
(HERE / 'acceptance-results.json').write_text(json.dumps(checks, indent=2, ensure_ascii=False))
print(json.dumps({'scope': {k:v for k,v in scope.items() if k!='snapshot_file_hashes'}, 'build_exit_codes':[v['exit_code'] for v in build_results], 'checks':len(checks),'failures':[c for c in checks if not c['passed']]},ensure_ascii=False,indent=2))
