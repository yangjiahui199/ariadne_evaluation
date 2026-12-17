import datetime
import json
import pathlib
import re
import sys

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'validator-lib'))
import jsonschema


def read(p):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            assert k not in result, 'duplicate JSON key: ' + k
            result[k] = v
        return result
    return json.loads(p.read_text(), object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def t(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None


c = read(V / 'candidate.json')
s = read(B / 'case_snapshot/evaluation/collected.schema.json')
i = read(B / 'collection/collect-input.json')
rules = read(B / 'case_snapshot/evaluation/scoring.json')
jsonschema.Draft202012Validator(s, format_checker=jsonschema.FormatChecker()).validate(c)
assert c['run'] == i['run']
end = t(c['run']['ended_at'])
start = t(c['run']['started_at'])
attempts = {a['attempt_id']: a for a in c['stage_attempts']}
assert len(attempts) == len(c['stage_attempts'])
task_ids = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(set(task_ids)) == len(task_ids)
planned = rules['deliveries']
assert {d['delivery_id'] for d in c['deliveries']} == {d['delivery_id'] for d in planned}
expected = {(d['delivery_id'], r) for d in planned for r in d['requirement_ids']}
actual = [(r['delivery_id'], r['requirement_id']) for r in c['requirement_checks']]
assert len(set(actual)) == len(actual) and set(actual) == expected
for d in c['deliveries']:
    assert t(d['window_opened_at']) == start and t(d['cutoff_at']) == end
    assert t(d['snapshot_at']) <= end
    assert t(d['finished_at']) <= end
    assert len({r['attempt_id'] for r in d['stage_refs']}) == len(d['stage_refs'])
    for ref in d['stage_refs']:
        a = attempts[ref['attempt_id']]
        if ref['use'] == 'current':
            assert a['delivery_id'] == d['delivery_id'] and ref['reused_at'] is None
for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert start <= t(a[key]) <= end, (a['attempt_id'], key)
    if a['submitted_at'] and a['started_at']:
        assert t(a['submitted_at']) <= t(a['started_at'])
    if a['started_at'] and a['finished_at']:
        assert t(a['started_at']) <= t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert t(a['finished_at']) <= t(a['result_observed_at'])
wait_ids = []
for w in c['ab_cd_wait_traces']:
    a = attempts[w['attempt_id']]
    assert w['task_id'] == a['task_id'] and w['stage'] == a['stage']
    for event in w['waits']:
        wait_ids.append(event['wait_id'])
        lo, hi = event['lower_bound_seconds'], event['upper_bound_seconds']
        assert lo is None or hi is None or lo <= hi
assert len(set(wait_ids)) == len(wait_ids)
usage_ids = [(u['session_id'], u['call_id']) for u in c['model_usage']]
assert len(set(usage_ids)) == len(usage_ids)
assert c['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in c['model_usage'])

paths = set()


def evidence_walk(node):
    if isinstance(node, dict):
        if set(node) == {'path', 'locator', 'origin', 'note'}:
            p = pathlib.Path(node['path'])
            assert not p.is_absolute(), node
            assert '..' not in p.parts, node
            p = B / p
            assert p.exists(), node
            paths.add(node['path'])
            if node['origin'] == 'collector':
                assert node['path'].startswith('collection/verification/'), node
            if node['origin'] == 'run':
                assert node['path'].startswith('evidences/'), ('non-runtime evidence marked as runtime', node)
            if node['locator']:
                for first, last in re.findall(r'\bL(\d+)(?:-L?(\d+))?\b', node['locator']):
                    assert int(last or first) <= sum(1 for _ in p.open()), node
        else:
            for value in node.values():
                evidence_walk(value)
    elif isinstance(node, list):
        for value in node:
            evidence_walk(value)


evidence_walk(c)
records = read(V / 'verification-results.json')
assert all(r['exit_code'] == 0 for r in records)
probe = (V / 'probe.log').read_text()
for name in ['TestBenchmarkFloat64Exponent', 'TestBenchmarkFloat32Encoder',
             'TestBenchmarkFloatTypeCompat', 'TestBenchmarkDecodeEncodeRoundtrip']:
    assert '--- PASS: ' + name in probe

# Reconstruct the final source and new test from the original case tree and
# run-recorded edits. This checks the runtime source identity's archive binding
# without substituting the archive fingerprint for a source_snapshot ID.
session = B / i['sessions'][0]['path']
final_sources = {'encode.go': (B / 'case_snapshot/setups/toml/encode.go').read_text()}
edit_events = []
for line, text in enumerate(session.open(), 1):
    e = json.loads(text)
    p = e.get('payload', {})
    if e['type'] != 'response_item' or p.get('type') != 'function_call':
        continue
    if p.get('name') not in ['Write', 'Edit']:
        continue
    arg = json.loads(p['arguments'])
    name = pathlib.Path(arg['file_path']).name
    if name not in ['encode.go', 'encode_float_test.go']:
        continue
    edit_events.append(line)
    if p['name'] == 'Write':
        final_sources[name] = arg['content']
    else:
        old, new = arg['old_string'], arg['new_string']
        assert old in final_sources[name]
        final_sources[name] = final_sources[name].replace(old, new, 1)
for name, content in final_sources.items():
    archive = B / 'evidences/delivery-snapshots/burntsushi-toml-float-exponent' / name
    assert content == archive.read_text(), name
report = dict(schema_valid=True, reference_and_time_checks=True,
              evidence_paths_checked=len(paths), attempt_ids_checked=len(attempts),
              wait_ids_checked=len(wait_ids), usage_ids_checked=len(usage_ids),
              requirement_pairs_checked=len(actual), independent_commands_passed=len(records),
              runtime_source_reconstruction_matches_archive=True, source_edit_lines=edit_events)
(V / 'collection-validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
