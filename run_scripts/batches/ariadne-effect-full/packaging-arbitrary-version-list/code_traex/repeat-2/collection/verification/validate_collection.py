import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())

def no_duplicates(pairs):
    obj = {}
    for key, value in pairs:
        assert key not in obj, 'duplicate JSON key: ' + key
        obj[key] = value
    return obj

o = json.loads(Path(I['output_file']).read_text(), object_pairs_hook=no_duplicates,
               parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(o)
assert o['run'] == I['run']
attempts = {a['attempt_id']: a for a in o['stage_attempts']}
assert len(attempts) == len(o['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']}) == sum(a['task_id'] is not None for a in attempts.values())
assert len({(u['session_id'], u['call_id']) for u in o['model_usage']}) == len(o['model_usage'])
sc = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
for d in o['deliveries']:
    assert d['cutoff_at'] <= o['run']['ended_at']
    if d['finished_at']:
        assert d['window_opened_at'] <= d['finished_at'] <= d['cutoff_at']
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use'] == 'current' and attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    required = set(next(x['requirement_ids'] for x in sc['deliveries'] if x['delivery_id'] == d['delivery_id']))
    actual = [r['requirement_id'] for r in o['requirement_checks'] if r['delivery_id'] == d['delivery_id']]
    assert len(actual) == len(set(actual)) and set(actual) == required
    assert all(r['source_snapshot'] == d['source_snapshot'] for r in o['requirement_checks'])

def t(x):
    return dt.datetime.fromisoformat(x.replace('Z', '+00:00'))

for a in attempts.values():
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[key]:
            assert t(o['run']['started_at']) <= t(a[key]) <= t(o['run']['ended_at'])
    if a['started_at'] and a['finished_at']:
        assert t(a['started_at']) <= t(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert t(a['finished_at']) <= t(a['result_observed_at'])

wait_ids = set()
for w in o['ab_cd_wait_traces']:
    a = attempts[w['attempt_id']]
    assert w['task_id'] == a['task_id'] and w['stage'] == a['stage']
    for e in w['waits']:
        assert e['wait_id'] not in wait_ids
        wait_ids.add(e['wait_id'])
        assert e['lower_bound_seconds'] <= e['upper_bound_seconds']

evidence_count = 0
line_counts = {}

def inspect(node):
    global evidence_count
    if isinstance(node, dict):
        if {'path', 'locator', 'origin', 'note'} <= node.keys():
            p = Path(node['path'])
            if not p.is_absolute():
                p = B / p
            assert p.exists(), str(p)
            assert node['origin'] != 'collector' or p.is_relative_to(V)
            assert node['origin'] != 'run' or p.is_relative_to(B / 'evidences'), 'non-runtime evidence marked as runtime: ' + str(p)
            for n in re.findall(r'(?:^|,)L(\d+)(?:,|$)', node['locator'] or ''):
                if p not in line_counts:
                    line_counts[p] = len(p.read_text().splitlines())
                assert int(n) <= line_counts[p], (str(p), n)
            evidence_count += 1
        for x in node.values():
            inspect(x)
    elif isinstance(node, list):
        for x in node:
            inspect(x)

inspect(o)
assert o['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in o['model_usage'])
result = dict(schema='passed', duplicate_keys='none', evidence_paths='passed', evidence_origins='passed', id_references='passed', time_associations='passed',
              output_file=I['output_file'], evidence_references=evidence_count, attempt_count=len(attempts), usage_calls=len(o['model_usage']),
              note='校验输出结构及事实关联；不评分，不创建平台任务，不写完成标志。')
(V / 'validation.log').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(result, ensure_ascii=False))
