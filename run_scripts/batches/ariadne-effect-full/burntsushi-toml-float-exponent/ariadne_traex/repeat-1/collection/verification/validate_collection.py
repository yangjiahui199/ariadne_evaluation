import collections
import datetime
import json
import sys
from pathlib import Path

VER = Path(__file__).resolve().parent
ROOT = VER.parents[1]
sys.path.insert(0, str(VER / 'schema-deps'))
import jsonschema


def no_duplicate_keys(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('Duplicate JSON key: ' + k)
        out[k] = v
    return out


def date(value):
    return datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))


inp = json.loads((ROOT / 'collection/collect-input.json').read_text())
data = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=no_duplicate_keys,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((Path(inp['case_root']) / 'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator.check_schema(schema)
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, '\n'.join(str(x) for x in errors)
assert data['run'] == inp['run']
stages = data['stage_attempts']
ids = {s['attempt_id'] for s in stages}
assert len(ids) == len(stages)
assert all(r['attempt_id'] in ids for d in data['deliveries'] for r in d['stage_refs'])
assert len({s['task_id'] for s in stages if s['task_id']}) == sum(s['task_id'] is not None for s in stages)
assert len({(u['session_id'], u['call_id']) for u in data['model_usage']}) == len(data['model_usage'])
refs = []


def walk(value):
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            refs.append(value)
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)


walk(data)
assert all((ROOT / x['path']).exists() for x in refs)
assert all(not Path(x['path']).is_absolute() for x in refs)
assert all(x['path'].startswith('collection/verification/') for x in refs if x['origin'] == 'collector')
runtime_source_roots = [(ROOT / source['path']).resolve() for source in inp['sources']]
for ref in refs:
    if ref['origin'] == 'run':
        actual = (ROOT / ref['path']).resolve()
        assert any(actual == root or root in actual.parents for root in runtime_source_roots), ('Non-runtime evidence marked as runtime', ref)
for trace in data['ab_cd_wait_traces']:
    row = next(s for s in stages if s['attempt_id'] == trace['attempt_id'])
    assert row['task_id'] == trace['task_id'] and row['stage'] == trace['stage']
    assert len({x['wait_id'] for x in trace['waits']}) == len(trace['waits'])
    for event in trace['waits']:
        assert event['lower_bound_seconds'] <= event['upper_bound_seconds']
for stage in stages:
    if stage['task_id']:
        assert date(stage['submitted_at']) <= date(stage['started_at']) <= date(stage['finished_at']) <= date(stage['result_observed_at']) <= date(data['run']['ended_at'])
    elif stage['result_observed_at']:
        assert date(stage['result_observed_at']) <= date(data['run']['ended_at'])
assert data['deliveries'][0]['cutoff_at'] == data['run']['ended_at']
assert date(data['deliveries'][0]['finished_at']) <= date(data['deliveries'][0]['cutoff_at'])
assert date(data['deliveries'][0]['snapshot_at']) <= date(data['deliveries'][0]['cutoff_at'])
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])
declared = json.loads((Path(inp['case_root']) / 'evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids']
assert sorted(declared) == sorted(x['requirement_id'] for x in data['requirement_checks'])
raw_messages = json.loads(Path(inp['messages_file']).read_text())
for raw, collected in zip(raw_messages, data['messages']):
    assert all(raw[k] == collected[k] for k in ['message_order', 'sent_at', 'received_at', 'responded_at'])
assert len(raw_messages) == len(data['messages'])
checks = [
    'UTF-8 single JSON object without duplicate keys or nonfinite numbers',
    'Draft 2020-12 schema including date-time format validation',
    'Run identity and message timestamps exactly match runner evidence',
    'Unique attempt/task/model-call/wait IDs',
    'Delivery/stage/wait references',
    'Every evidence path exists and uses run-relative paths',
    'Collector-origin evidence confined to collection/verification',
    'Runtime-origin evidence confined to runner-declared sources',
    'Platform chronology and run cutoff',
    'All declared requirement IDs represented exactly once',
    'Token arithmetic excludes cached/reasoning subsets',
]
(VER / 'schema-validation.log').write_text('\n'.join(x + ': PASS' for x in checks) + '\n')
print('Schema and evidence association validation passed.')
print(json.dumps({'evidence_references': len(refs), 'stage_attempts': len(stages),
                  'model_calls': len(data['model_usage']),
                  'requirements': {x['requirement_id']: x['status'] for x in data['requirement_checks']}}, ensure_ascii=False))
