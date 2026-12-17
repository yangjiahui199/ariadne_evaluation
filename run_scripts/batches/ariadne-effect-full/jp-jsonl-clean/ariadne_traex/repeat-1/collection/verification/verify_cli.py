import json
import os
import pathlib
import selectors
import subprocess
import tempfile

V = pathlib.Path(__file__).resolve().parent
SRC = V / 'candidate-src'
BIN = SRC / 'jp'
records = []
env = os.environ.copy()
env.pop('JP_UNQUOTED', None)

def check(name, requirement, args, data=b'', code=0, output=None, err_contains=None, extra_env=None, input_path=None, output_path=None):
    e = env.copy()
    e.update(extra_env or {})
    kwargs = dict(cwd=SRC, env=e, stderr=subprocess.PIPE, timeout=20)
    kwargs['stdout'] = open(output_path, 'wb') if output_path else subprocess.PIPE
    if input_path:
        kwargs['stdin'] = open(input_path, 'rb')
    else:
        kwargs['input'] = data
    p = subprocess.run([str(BIN)] + args, **kwargs)
    stdout = p.stdout or b''
    passed = p.returncode == code and (output is None or stdout == output) and (err_contains is None or err_contains.encode() in p.stderr)
    records.append(dict(name=name, requirement_id=requirement, args=args, input_bytes=len(data), expected_code=code, actual_code=p.returncode, expected_stdout=output.decode() if output is not None else None, stdout=stdout.decode(errors='replace')[:1500], stderr=p.stderr.decode(errors='replace')[:1500], passed=passed))
    if input_path: kwargs['stdin'].close()
    if output_path: kwargs['stdout'].close()

with tempfile.TemporaryDirectory(dir=V) as tmp:
    tmp = pathlib.Path(tmp)
    inp = tmp / 'input.jsonl'
    inp.write_bytes(b'12\r\n\t\n6')
    expr = tmp / 'expr'
    expr.write_text('@')
    for flag in ['-f', '--filename']:
        check('file-' + flag, 'input_and_framing', ['--jsonl', flag, str(inp), '@'], output=b'12\n6\n')
    check('stdin-framing', 'input_and_framing', ['--jsonl', '--on-error=skip', '@'], b'1\r\n \t\n{}{bad}\nnull\ntrue', 2, b'1\nnull\ntrue\n', 'line 3: invalid JSON')
    for data in [b'{}{}\n', b'1 garbage\n']:
        check('single-value-' + str(data), 'input_and_framing', ['--jsonl', '@'], data, 2, b'', 'line 1: invalid JSON')
    for flag in ['-e', '--expr-file']:
        check('expr-' + flag, 'expressions_and_streaming', ['--jsonl', flag, str(expr)], b'{}\n1\n', output=b'{}\n1\n')
    check('compact-null-order', 'output_format_and_flags', ['--jsonl', '-c', 'missing'], b'{}\n{"a":1}\n', output=b'null\nnull\n')
    check('compact-object', 'output_format_and_flags', ['--jsonl', '@'], b'{ "a" : 1 }\n', output=b'{"a":1}\n')
    for flag in ['--ast', '-u', '--unquoted']:
        check('conflict-' + flag, 'output_format_and_flags', ['--jsonl', flag, '@'], b'{}\n', 1)
    check('env-conflict', 'output_format_and_flags', ['--jsonl', '@'], b'{}\n', 1, extra_env={'JP_UNQUOTED': 'true'})
    check('env-false', 'output_format_and_flags', ['--jsonl', '@'], b'{}\n', 0, b'{}\n', extra_env={'JP_UNQUOTED': 'false'})
    check('flag-false', 'output_format_and_flags', ['--jsonl', '--unquoted=false', '@'], b'{}\n', 0, b'{}\n')
    for mode in ['stop', 'skip']:
        expected = b'"Ada"\n' + (b'"Lin"\n' if mode == 'skip' else b'')
        check('bad-json-' + mode, 'record_errors', ['--jsonl', '--on-error=' + mode, 'name'], b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n', 2, expected, 'line 2: invalid JSON')
        check('bad-evaluation-' + mode, 'record_errors', ['--jsonl', '--on-error=' + mode, 'sort(@)'], b'[2,1]\n1\n[4,3]\n', 2, b'[1,2]\n' + (b'[3,4]\n' if mode == 'skip' else b''), 'line 2: evaluation error')
        check('bad-length-' + mode, 'record_errors', ['--jsonl', '--max-record-bytes=2', '--on-error=' + mode, '@'], b'12\r\n345\r\n6', 2, b'12\n' + (b'6\n' if mode == 'skip' else b''), 'line 2: record too long')
    check('raw-byte-boundaries', 'byte_limit', ['--jsonl', '--max-record-bytes=4', '--on-error=skip', '@'], b'"\xc3\xa9"\r\n"\xc3\xa9" \n1\n', 2, b'"\xc3\xa9"\n1\n', 'line 2: record too long')
    check('oversize-blank-recovery', 'byte_limit', ['--jsonl', '--max-record-bytes=2', '--on-error=skip', '@'], b' ' * 2000000 + b'\n12\n', 2, b'12\n', 'line 1: record too long')
    n = 10485776
    check('default-N-Nplus1', 'byte_limit', ['--jsonl', '--on-error=skip', '@'], b' ' * (n - 1) + b'1\r\n' + b' ' * n + b'1\n2\n', 2, b'1\n2\n', 'line 2: record too long')
    for n in ['1', '67108864']:
        check('range-allowed-' + n, 'byte_limit', ['--jsonl', '--max-record-bytes=' + n, '@'], b'1\n', output=b'1\n')
    for n in ['0', '-1', '67108865', 'abc', '1.5', '']:
        check('range-reject-' + n, 'fatal_errors', ['--jsonl', '--max-record-bytes=' + n, '@'], b'1\n', 1)
    for args in [['--jsonl', '--on-error=no', '@'], ['--jsonl', '['], ['--jsonl'], ['--jsonl', '-e', str(tmp / 'missing')], ['--jsonl', '-f', str(tmp / 'missing'), '@'], ['--on-error=stop', '@'], ['--max-record-bytes=2', '@'], ['--jsonl', '--unknown', '@']]:
        check('fatal-options-' + str(args), 'fatal_errors', args, b'{}\n', 1)
    check('empty-input', 'fatal_errors', ['--jsonl', '@'], b'', output=b'')
    check('read-failure-skip', 'fatal_errors', ['--jsonl', '--on-error=skip', '-f', str(tmp), '@'], b'', 3)
    check('write-failure-skip', 'fatal_errors', ['--jsonl', '--on-error=skip', '@'], b'1\n', 3, output_path='/dev/full')
    check('serialization-failure-skip', 'fatal_errors', ['--jsonl', '--on-error=skip', 'sum(@)'], b'[1e308,1e308]\n[1,2]\n', 3, b'', 'marshalling')
    p = subprocess.Popen([str(BIN), '--jsonl', 'name'], cwd=SRC, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdin.write(b'{"name":"Ada"}\n')
    p.stdin.flush()
    selector = selectors.DefaultSelector()
    selector.register(p.stdout, selectors.EVENT_READ)
    ready = bool(selector.select(timeout=4))
    first = p.stdout.readline() if ready else b''
    open_at_output = not p.stdin.closed and p.poll() is None
    p.stdin.close()
    p.wait(timeout=5)
    records.append(dict(name='output-before-EOF', requirement_id='expressions_and_streaming', ready=ready, stdin_open_at_output=open_at_output, stdout=first.decode(), actual_code=p.returncode, passed=ready and open_at_output and first == b'"Ada"\n' and p.returncode == 0))

(V / 'cli-results.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n')
for x in records:
    if not x['passed']: print('FAILED', json.dumps(x, ensure_ascii=False))
print('checks', len(records), 'passed', sum(x['passed'] for x in records))
