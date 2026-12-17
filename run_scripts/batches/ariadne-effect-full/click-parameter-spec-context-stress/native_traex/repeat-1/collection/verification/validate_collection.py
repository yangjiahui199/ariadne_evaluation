import importlib.util
import json
import re
from datetime import datetime
from pathlib import Path

import jsonschema

B = Path(__file__).resolve().parents[2]
V = B / 'collection/verification'
inp = json.loads((B / 'collection/collect-input.json').read_text())
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())

def unique_pairs(pairs):
    out = {}
    for key, value in pairs:
        assert key not in out, f'duplicate JSON key: {key}'
        out[key] = value
    return out

d = json.loads(Path(inp['output_file']).read_text(), object_pairs_hook=unique_pairs,
               parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run'] == inp['run']
assert len(d['messages']) == 1 and len(d['deliveries']) == 1
assert len({a['attempt_id'] for a in d['stage_attempts']}) == len(d['stage_attempts'])
attempts = {a['attempt_id']: a for a in d['stage_attempts']}
assert len({a['task_id'] for a in d['stage_attempts'] if a['task_id']}) == 6
for delivery in d['deliveries']:
    assert len({x['attempt_id'] for x in delivery['stage_refs']}) == len(delivery['stage_refs'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id'] == delivery['delivery_id']
for t in d['ab_cd_wait_traces']:
    assert t['attempt_id'] in attempts
    assert attempts[t['attempt_id']]['task_id'] == t['task_id']
    assert attempts[t['attempt_id']]['stage'] == t['stage']
    assert len({w['wait_id'] for w in t['waits']}) == len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
assert {r['requirement_id'] for r in d['requirement_checks']} == set(json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries'][0]['requirement_ids'])
assert len({(u['session_id'], u['call_id']) for u in d['model_usage']}) == len(d['model_usage'])
assert d['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in d['model_usage'])

def timestamp(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))

start, end = map(timestamp, [d['run']['started_at'], d['run']['ended_at']])
for a in d['stage_attempts']:
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k] is not None: assert start <= timestamp(a[k]) <= end, (a['attempt_id'], k)
    if a['started_at'] is not None and a['finished_at'] is not None:
        assert timestamp(a['started_at']) <= timestamp(a['finished_at'])
    if a['finished_at'] is not None and a['result_observed_at'] is not None:
        assert timestamp(a['finished_at']) <= timestamp(a['result_observed_at'])
for delivery in d['deliveries']:
    assert delivery['cutoff_at'] == d['run']['ended_at']
    assert start <= timestamp(delivery['snapshot_at']) <= end

evidence_count = 0
line_counts = {}
def check_evidence(obj):
    global evidence_count
    if isinstance(obj, dict):
        if all(k in obj for k in ['path', 'locator', 'origin', 'note']):
            p = Path(obj['path'])
            assert not p.is_absolute(), obj['path']
            p = B / p
            assert p.exists(), obj['path']
            assert obj['origin'] != 'run' or obj['path'].startswith('evidences/'), ('non-runtime evidence marked as runtime', obj['path'])
            assert obj['origin'] != 'collector' or obj['path'].startswith('collection/verification/')
            if obj['locator']:
                match = re.match(r'line (\d+)(?:;|$)', obj['locator'])
                if match:
                    if p not in line_counts: line_counts[p] = len(p.read_text().splitlines())
                    assert 1 <= int(match.group(1)) <= line_counts[p]
            evidence_count += 1
        for value in obj.values(): check_evidence(value)
    elif isinstance(obj, list):
        for value in obj: check_evidence(value)
check_evidence(d)

spec = importlib.util.spec_from_file_location('case_context_validator', B / 'case_snapshot/evaluation/check_context.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
module.context_metrics(json.loads((B / 'case_snapshot/setups/context-replay/manifest.json').read_text()), d)
text = ('JSON object and Schema validation passed.\n'
        'Run identity matches collect-input exactly.\n'
        'ID uniqueness, stage references, task associations, and requirement coverage passed.\n'
        'Recorded stage timestamps are within the run and ordered.\n'
        'Evidence paths exist, collector evidence stays under collection/verification, and line locators are in range.\n'
        'Usage totals match deduplicated calls; context manifest references passed.\n'
        f'Evidence references checked: {evidence_count}.\n')
(V / 'validation.log').write_text(text)
print(text)
