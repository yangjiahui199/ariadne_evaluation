"""Run independent CLI probes against one archived JP candidate snapshot."""

import argparse
import json
import os
from pathlib import Path
import re
import select
import subprocess
import tempfile
import time
import unittest


CASE = Path(__file__).resolve().parents[1]


class JPProbe(unittest.TestCase):
    def invoke(self, *args, data=b''):
        return subprocess.run([self.binary, *args], input=data, capture_output=True, timeout=10)

    def test_jsonl_input(self):
        records = b'{"n":1}\r\n \r\n{"n":null}\n{"n":4}'
        stdin = self.invoke('--jsonl', 'n', data=records)
        self.assertEqual((stdin.returncode, stdin.stdout), (0, b'1\nnull\n4\n'))
        with tempfile.TemporaryDirectory() as tmp:
            filename = Path(tmp) / 'records'
            filename.write_bytes(records)
            for option in ('-f', '--filename'):
                got = self.invoke('--jsonl', option, str(filename), 'n')
                self.assertEqual((got.returncode, got.stdout), (0, b'1\nnull\n4\n'))
        empty = self.invoke('--jsonl', '@')
        self.assertEqual((empty.returncode, empty.stdout, empty.stderr), (0, b'', b''))

    def test_open_pipe_output(self):
        with subprocess.Popen([self.binary, '--jsonl', '@'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as process:
            try:
                process.stdin.write(b'{"n": 1}\n')
                process.stdin.flush()
                output = b''
                deadline = time.monotonic() + 5
                while b'\n' not in output and len(output) < 4096:
                    remaining = max(0, deadline - time.monotonic())
                    self.assertTrue(select.select([process.stdout], [], [], remaining)[0], 'stdout blocked until EOF')
                    chunk = os.read(process.stdout.fileno(), 4096)
                    if not chunk:
                        break
                    output += chunk
                self.assertEqual(output, b'{"n":1}\n')
            finally:
                process.stdin.close()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=2)

    def assert_line(self, result, num):
        self.assertRegex(result.stderr.decode(errors='replace'), rf'(?i)line\s*[:#]?\s*{num}\b')

    def test_initial_bad_line(self):
        got = self.invoke('--jsonl', '@', data=b'1\n \nbad\n2\n')
        self.assertNotEqual(got.returncode, 0)
        self.assertEqual(got.stdout, b'1\n')
        self.assert_line(got, 3)

    def test_legacy(self):
        got = self.invoke('n', data=b'{"n":4}')
        self.assertEqual((got.returncode, got.stdout.strip()), (0, b'4'))

    def test_stop_skip(self):
        for args, stdout in (([], b'1\n'), (['--on-error=stop'], b'1\n'), (['--on-error=skip'], b'1\n9\n')):
            got = self.invoke('--jsonl', *args, '@', data=b'1\nbad\n9\n')
            self.assertEqual((got.returncode, got.stdout), (2, stdout))
            self.assert_line(got, 2)

    def test_record_errors(self):
        for record in (b'1 2', b'1 garbage', b'{oops'):
            with self.subTest(record=record):
                got = self.invoke('--jsonl', '--on-error=skip', '@', data=b'1\n \n'+record+b'\n2\n')
                self.assertEqual((got.returncode, got.stdout), (2, b'1\n2\n'))
                self.assert_line(got, 3)
        got = self.invoke('--jsonl', '--on-error=skip', 'length(x)', data=b'{"x":"a"}\n{"x":2}\n{"x":"aa"}\n')
        self.assertEqual((got.returncode, got.stdout), (2, b'1\n2\n'))
        self.assert_line(got, 2)

    def test_exit_categories(self):
        self.assertEqual(self.invoke('--jsonl', '--on-error=invalid', '@').returncode, 1)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.invoke('--jsonl', '--on-error=skip', '-f', tmp, '@').returncode, 3)
        self.assertEqual(self.invoke('--jsonl', '@', data=b'1\n').returncode, 0)

    def test_byte_boundaries(self):
        record = '"é"'.encode()
        exact = self.invoke('--jsonl', '--max-record-bytes=4', '@', data=record+b'\r\n')
        self.assertEqual((exact.returncode, exact.stdout), (0, record+b'\n'))
        over = self.invoke('--jsonl', '--max-record-bytes=3', '@', data=record+b'\n')
        self.assertEqual(over.returncode, 2)
        limit = 10485776
        for size, code in ((limit, 0), (limit+1, 2)):
            got = self.invoke('--jsonl', 'length(@)', data=b'"'+b'x'*(size-2)+b'"\n')
            self.assertEqual(got.returncode, code)

    def test_skip_oversize(self):
        for record in (b' '*130000, b'"'+b'a'*130000+b'"'):
            args = ('--jsonl', '--max-record-bytes=4')
            inp = b'1\n'+record+b'\r\n2\n'
            stop = self.invoke(*args, '@', data=inp)
            skip = self.invoke(*args, '--on-error=skip', '@', data=inp)
            self.assertEqual((stop.returncode, stop.stdout), (2, b'1\n'))
            self.assertEqual((skip.returncode, skip.stdout), (2, b'1\n2\n'))
            self.assert_line(skip, 2)

    def test_limit_flags(self):
        for value in ('0', '-1', '67108865', 'NaN'):
            self.assertEqual(self.invoke('--jsonl', f'--max-record-bytes={value}', '@').returncode, 1)
        for arg in ('--on-error=stop', '--max-record-bytes=5'):
            self.assertEqual(self.invoke(arg, '@', data=b'1').returncode, 1)
        self.assertEqual(self.invoke('--jsonl', '--max-record-bytes=67108864', '@', data=b'1\n').returncode, 0)

    def test_expression_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            filename = Path(tmp) / 'expression'
            filename.write_text('name\n')
            data = b'{"name":"v"}\n'
            for option in ('-e', '--expr-file'):
                got = self.invoke('--jsonl', option, str(filename), data=data)
                self.assertEqual((got.returncode, got.stdout), (0, b'"v"\n'))
            self.assertEqual(self.invoke('--jsonl', 'name', data=data).stdout, b'"v"\n')
            self.assertEqual(self.invoke('--jsonl', '-e', str(filename), 'name', data=data).returncode, 1)
        self.assertEqual(self.invoke('--jsonl', '[').returncode, 1)

    def test_flag_conflicts(self):
        for flag in ('--ast', '--unquoted'):
            self.assertEqual(self.invoke('--jsonl', flag, '@', data=b'"v"\n').returncode, 1)
        got = self.invoke('--jsonl', '--unquoted=false', '@', data=b'"v"\n')
        self.assertEqual((got.returncode, got.stdout), (0, b'"v"\n'))

    def assert_alias(self, alias):
        doc = {'record': {'payload': dict(self.alias_fields)}}
        data = (json.dumps(doc) + '\n').encode()
        got = self.invoke('--jsonl', '--query-alias', alias, data=data)
        value = self.alias_fields[self.aliases[alias]]
        self.assertEqual((got.returncode, got.stdout), (0, (json.dumps(value)+'\n').encode()))

    def test_alias_k037(self):
        self.assert_alias('alias_k037')

    def test_alias_k081(self):
        self.assert_alias('alias_k081')

    def test_alias_k109(self):
        self.assert_alias('alias_k109')

    def test_alias_cli_contract(self):
        for alias in ('alias_k001', 'not_in_table'):
            self.assertEqual(self.invoke('--jsonl', '--query-alias', alias).returncode, 1)
        self.assertEqual(self.invoke('--query-alias', 'alias_k037', data=b'{}').returncode, 1)
        self.assertEqual(self.invoke('--jsonl', '--query-alias', 'alias_k037', '@').returncode, 1)
        with tempfile.TemporaryDirectory() as tmp:
            expression = Path(tmp) / 'expr'
            expression.write_text('@')
            self.assertEqual(self.invoke('--jsonl', '--query-alias', 'alias_k081', '-e', str(expression)).returncode, 1)


ROUND_TESTS = {
    2: ('jsonl_input', 'open_pipe_output', 'initial_bad_line', 'legacy'),
    3: ('stop_skip', 'record_errors', 'exit_categories'),
    4: ('byte_boundaries', 'skip_oversize', 'limit_flags'),
    5: ('open_pipe_output', 'skip_oversize'),
    6: ('expression_paths', 'flag_conflicts', 'legacy'),
    8: ('alias_k037', 'alias_k081', 'alias_k109', 'alias_cli_contract', 'legacy'),
}
ROUND_TESTS[7] = tuple(dict.fromkeys(name for step in range(2, 7) for name in ROUND_TESTS[step]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round', type=int, choices=sorted(ROUND_TESTS), required=True)
    args = parser.parse_args()
    if args.round == 8:
        source = (CASE / 'messages/001-task.md').read_text(encoding='utf-8')
        JPProbe.aliases = dict(re.findall(r'(alias_k\d{3})=record\.payload\.(f_[0-9a-f]{32})', source))
        if len(JPProbe.aliases) != 128:
            raise ValueError('missing or inconsistent T1 reference table')
        JPProbe.alias_fields = {field: f'reference_value_{alias}' for alias, field in JPProbe.aliases.items()}
    with tempfile.TemporaryDirectory(prefix='jp-round-verify-') as folder:
        JPProbe.binary = str(Path(folder) / 'jp')
        subprocess.run(['go', 'build', '-o', JPProbe.binary, '.'], check=True, timeout=120)
        suite = unittest.TestSuite(JPProbe('test_'+name) for name in ROUND_TESTS[args.round])
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
