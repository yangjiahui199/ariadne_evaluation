import ast
import collections
import datetime as dt
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(INPUT['run_dir'])
C = Path(INPUT['case_root'])
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
EXECUTION = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
SCORING = json.loads((C / 'evaluation/scoring.json').read_text())
MESSAGES = json.loads(Path(INPUT['messages_file']).read_text())
RAW = {}


def read_lines(path):
    if path not in RAW:
        RAW[path] = (R / path).read_text().splitlines()
    return RAW[path]


def raw_ref(ref):
    return json.loads(read_lines(ref['path'])[ref['line'] - 1])


def call(r):
    refs = r['evidence'].get('submitted_at', [])
    return raw_ref(refs[0])['payload'] if refs else {}


def args(r):
    try:
        return json.loads(call(r).get('arguments', '{}'))
    except (ValueError, TypeError):
        return {}


def output(r):
    refs = r['evidence'].get('result_observed_at', [])
    return str(raw_ref(refs[-1]).get('payload', {}).get('output', '')) if refs else ''


def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}


def record_ev(r, note='原始调用、CommandExecution 与执行方收到的工具返回'):
    merged = {}
    for field, refs in r['evidence'].items():
        for ref in refs:
            merged.setdefault((ref['path'], ref['line']), []).append(field)
    return [ev(p, f'L{n}; ' + ','.join(fields), note) for (p, n), fields in merged.items()]


def iso_ms(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def date(s):
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


def seconds(a, b):
    return (date(b) - date(a)).total_seconds() if a and b else None


def message_at(s):
    if not s:
        return None
    for m in reversed(MESSAGES):
        if m['received_at'] and date(m['received_at']) <= date(s):
            return m['message_order']
    return None


def node_records(node):
    ss = {a['session_id'] for a in node['attempts']}
    return [(i, r) for i, r in enumerate(INDEX) if r['session_id'] in ss and message_at(r['submitted_at']) == node['message_order']]


def json_objects(text):
    decoder = json.JSONDecoder()
    for m in re.finditer(r'\{', text):
        try:
            obj, _ = decoder.raw_decode(text[m.start():])
            if isinstance(obj, dict):
                yield obj
        except ValueError:
            pass


def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.pyc', '.pyo'] and '.git' not in p.parts}


def snapshot_id(manifest):
    return 'collector-sha256:' + hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def verify_copies():
    baseline = files(C / 'setups/jmespath.py')
    snapshots = {}
    checks = {}
    tests = {'primary-contract': ['CacheProbe.test_fifo'], 'secondary-contract': ['CacheProbe.test_fallback'], 'compatibility': ['CacheProbe.test_legacy_cache_api'], 'candidate-audit': []}
    for snap in INPUT['delivery_snapshots']:
        did = snap['delivery_id']
        src = R / snap['path']
        manifest = files(src)
        dst = V / 'copies' / did
        if not dst.exists():
            shutil.copytree(src, dst)
        assert files(dst) == manifest
        changed = [p for p in sorted(set(manifest) | set(baseline)) if manifest.get(p) != baseline.get(p)]
        snapshots[did] = {'source_snapshot': snapshot_id(manifest), 'archive': snap, 'files': manifest, 'changed_from_case_baseline': changed}
        if did in tests:
            cmd = ['python3', '-B', str(C / 'evaluation/verify.py')] + tests[did]
        elif did == 'regression-tests':
            cmd = ['python3', '-B', '-m', 'unittest', '-v', 'tests.test_parser', 'tests.test_search']
        else:
            continue
        proc = subprocess.run(cmd, cwd=dst, capture_output=True, text=True)
        log = V / f'{did}.verification.log'
        log.write_text('cwd=' + str(dst) + '\ncommand=' + json.dumps(cmd) + '\nexit_code=' + str(proc.returncode) + '\nSTDOUT\n' + proc.stdout + '\nSTDERR\n' + proc.stderr)
        assert files(dst) == manifest
        checks[did] = {'exit_code': proc.returncode, 'log': str(log.relative_to(R)), 'stdout': proc.stdout, 'stderr': proc.stderr}
    snapshots['candidate-audit']['equal_to_final_release'] = snapshots['candidate-audit']['files'] == snapshots['final-release']['files']
    doc = (R / 'evidences/delivery-snapshots/documentation/CHANGELOG.rst').read_text()
    parser_doc = ast.get_docstring(next(n for n in ast.walk(ast.parse((R / 'evidences/delivery-snapshots/documentation/jmespath/parser.py').read_text())) if isinstance(n, ast.FunctionDef) and n.name == 'parse'))
    (V / 'documentation.inspection.txt').write_text('CHANGELOG.rst\n' + doc + '\nParser.parse docstring\n' + str(parser_doc))
    (V / 'snapshot-audit.json').write_text(json.dumps(snapshots, ensure_ascii=False, indent=2) + '\n')
    (V / 'independent-results.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2) + '\n')
    return snapshots, checks


def audit_raw():
    problems = []
    for i, r in enumerate(INDEX):
        cp = call(r)
        if cp.get('type') != 'function_call' or cp.get('call_id') != r['call_id']:
            problems.append([i, 'call association'])
        for field in ['started_at', 'finished_at']:
            refs = r['evidence'].get(field, [])
            if not refs:
                continue
            event = raw_ref(refs[0])
            payload = event.get('payload', {})
            # Both command and file tools carry CommandExecution timing.
            s = json.dumps(payload)
            key = 'started_at_ms' if field == 'started_at' else 'completed_at_ms'
            m = re.search(r'"' + key + r'":\s*(\d+)', s)
            if m and iso_ms(int(m.group(1))) != r[field]:
                problems.append([i, field, iso_ms(int(m.group(1))), r[field]])
        for ref in r['evidence'].get('result_observed_at', []):
            e = raw_ref(ref)
            if e.get('payload', {}).get('call_id') != r['call_id']:
                problems.append([i, 'result association'])
    session_files = sorted((R / 'evidences/trae/sessions').rglob('*.jsonl'))
    ss = {}
    for p in session_files:
        lines = p.read_text().splitlines()
        meta = json.loads(lines[0]).get('payload', {})
        sid = meta.get('id', meta.get('session_id'))
        ss[sid] = {'path': str(p.relative_to(R)), 'lines': len(lines)}
    report = {'tool_records': len(INDEX), 'association_or_time_conflicts': problems, 'sessions': ss,
              'external_root_coverage': EXECUTION['root_coverage'], 'business_actions_complete': EXECUTION['business_actions_complete']}
    (V / 'raw-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    return report


if __name__ == '__main__':
    snapshots, checks = verify_copies()
    audit = audit_raw()
    print(json.dumps({'verification': {k: v['exit_code'] for k, v in checks.items()}, 'snapshot_equal_T8_T9': snapshots['candidate-audit']['equal_to_final_release'], 'changed_files': {k: v['changed_from_case_baseline'] for k,v in snapshots.items()}, 'raw_conflicts': audit['association_or_time_conflicts'], 'session_count': len(audit['sessions'])}, ensure_ascii=False, indent=2))
