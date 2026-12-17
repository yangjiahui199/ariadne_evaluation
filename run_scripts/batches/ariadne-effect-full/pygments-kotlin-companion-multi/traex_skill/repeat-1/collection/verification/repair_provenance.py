import copy
from datetime import datetime
import json
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B/'collection/collect-input.json').read_text())
archived = json.loads((B/'evidences/collect-input.json').read_text())
assert inp['run'] == archived['run']
assert inp['delivery_snapshots'] == archived['delivery_snapshots']
output = Path(inp['output_file'])

def unique_keys(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError('Duplicate JSON key: '+k)
        obj[k] = v
    return obj

candidate = json.loads(output.read_text(), object_pairs_hook=unique_keys)
before = copy.deepcopy(candidate)
changed = []
evidence_count = 0
runtime_roots = [(B/s['path']).resolve() for s in inp['sources']]

def walk(obj, location='$'):
    global evidence_count
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            if obj['path'] == 'collection/collect-input.json' and obj['origin'] == 'run':
                obj['path'] = 'evidences/collect-input.json'
                changed.append(location+'.path')
            resolved = (B/obj['path']).resolve()
            assert resolved.exists(), (location, obj['path'])
            if obj['origin'] == 'run':
                assert any(resolved.is_relative_to(root) for root in runtime_roots), (location, obj['path'])
            else:
                assert resolved.is_relative_to(V), (location, obj['path'])
        for k, value in obj.items():
            walk(value, location+'.'+k)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            walk(value, location+f'[{index}]')

walk(candidate)
assert len(changed) == 7, changed
expected = copy.deepcopy(before)
for delivery in expected['deliveries']:
    for evidence in delivery['evidence']:
        if evidence['path'] == 'collection/collect-input.json' and evidence['origin'] == 'run':
            evidence['path'] = 'evidences/collect-input.json'
assert candidate == expected, 'Unexpected candidate changes'
schema = json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(candidate)
assert candidate['run'] == inp['run']
attempts = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(attempts) == len(candidate['stage_attempts'])
delivery_ids = {d['delivery_id'] for d in candidate['deliveries']}
for d in candidate['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
    assert d['window_opened_at'] <= d['snapshot_at'] <= d['cutoff_at']
    assert d['finished_at'] is None or d['window_opened_at'] <= d['finished_at'] <= d['cutoff_at']
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in delivery_ids
    for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        if a[k] is not None:
            assert datetime.fromisoformat(a[k].replace('Z','+00:00')) <= datetime.fromisoformat(inp['run']['ended_at'].replace('Z','+00:00'))
for trace in candidate['ab_cd_wait_traces']:
    a = attempts[trace['attempt_id']]
    assert (a['task_id'], a['stage']) == (trace['task_id'], trace['stage'])
for check in candidate['requirement_checks']:
    assert check['delivery_id'] in delivery_ids
output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
reloaded = json.loads(output.read_text(), object_pairs_hook=unique_keys)
validator.validate(reloaded)
assert reloaded == candidate
report = dict(changed_paths=changed, archived_metadata_matches=True, schema_valid=True,
              runtime_origin_paths_within_declared_sources=True, collector_paths_within_verification_dir=True,
              recursive_evidence_paths_checked=evidence_count, references_and_times_valid=True,
              output_file=output.relative_to(B).as_posix(),
              note='本次来源引用修正及本地校验日志；不是调用方完成标志，未评分。')
(V/'provenance-repair-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(report, ensure_ascii=False))
