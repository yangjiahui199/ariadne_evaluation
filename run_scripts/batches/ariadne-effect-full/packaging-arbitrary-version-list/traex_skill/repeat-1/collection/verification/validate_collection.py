import json
import pathlib
from datetime import datetime

import jsonschema

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE.parent.parent
CONFIG = json.loads((RUN / 'collection/collect-input.json').read_text())
OUTPUT = pathlib.Path(CONFIG['output_file'])

def no_duplicates(pairs):
    output = {}
    for key, value in pairs:
        assert key not in output, 'duplicate JSON key: ' + key
        output[key] = value
    return output

def dt(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

data = json.loads(OUTPUT.read_text(), object_pairs_hook=no_duplicates,
                  parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
schema = json.loads((pathlib.Path(CONFIG['case_root']) / 'evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = list(validator.iter_errors(data))
assert not errors, '\n'.join(str(error) for error in errors)
assert data['run'] == CONFIG['run']
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
deliveries = {d['delivery_id']: d for d in data['deliveries']}
scoring = json.loads((pathlib.Path(CONFIG['case_root']) / 'evaluation/scoring.json').read_text())
assert set(deliveries) == {d['delivery_id'] for d in scoring['deliveries']}
for d in data['deliveries']:
    assert dt(d['cutoff_at']) <= dt(data['run']['ended_at'])
    assert dt(d['snapshot_at']) <= dt(d['cutoff_at'])
    assert dt(d['window_opened_at']) <= dt(d['started_at']) <= dt(d['finished_at']) <= dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and ref['reused_at'] is None
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    assert a['message_order'] == 1
    if a['started_at'] and a['finished_at']:
        assert dt(a['started_at']) <= dt(a['finished_at'])
    if a['finished_at']:
        assert dt(a['finished_at']) <= dt(a['result_observed_at']) <= dt(data['run']['ended_at'])
    assert dt(a['submitted_at']) <= dt(a['result_observed_at']) <= dt(data['run']['ended_at'])
wait_ids = set()
for t in data['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert t['task_id'] == a['task_id'] and t['stage'] == a['stage']
    for w in t['waits']:
        assert w['wait_id'] not in wait_ids
        wait_ids.add(w['wait_id'])
        assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
for d in scoring['deliveries']:
    expected = set(d['requirement_ids'])
    actual = [r['requirement_id'] for r in data['requirement_checks'] if r['delivery_id'] == d['delivery_id']]
    assert len(actual) == len(expected) and set(actual) == expected
call_ids = [(u['session_id'], u['call_id']) for u in data['model_usage']]
assert len(set(call_ids)) == len(call_ids)
assert data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage'])

references = []
line_counts = {}
runtime_roots = [(RUN / source['path']).resolve() for source in CONFIG['sources']]
def check_evidence(node):
    if isinstance(node, dict):
        if set(node) == {'path', 'locator', 'origin', 'note'}:
            path = pathlib.Path(node['path'])
            assert not path.is_absolute(), 'evidence path must be relative to this run'
            path = RUN / path
            assert path.exists(), 'missing evidence ' + node['path']
            if node['origin'] == 'run':
                resolved = path.resolve()
                assert any(resolved == root or root in resolved.parents for root in runtime_roots), \
                    'non-runtime evidence marked as runtime: ' + str(path)
            if node['origin'] == 'collector':
                assert pathlib.Path(CONFIG['verification_dir']) in path.resolve().parents
            if node['locator'] and node['locator'].startswith('line ') and path.suffix == '.jsonl':
                line = int(node['locator'].split()[1])
                if path not in line_counts:
                    line_counts[path] = len(path.read_text().splitlines())
                assert 1 <= line <= line_counts[path]
            references.append(node['path'])
        for value in node.values():
            check_evidence(value)
    elif isinstance(node, list):
        for value in node:
            check_evidence(value)
check_evidence(data)

record = dict(schema_validation='passed', duplicate_key_check='passed',
              reference_id_and_time_checks='passed', evidence_path_checks='passed', evidence_origin_checks='passed',
              run_identity_matches_input=True, attempts=len(attempts), platform_tasks=len(tasks),
              requirements=len(data['requirement_checks']), model_usage_calls=len(call_ids),
              wait_events=len(wait_ids), evidence_references=len(references),
              notes='仅校验收集结构、事实引用及时间关联，不分配权重或计算评分；不创建完成标志。')
(HERE / 'collection-validation.log').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(record, ensure_ascii=False))
