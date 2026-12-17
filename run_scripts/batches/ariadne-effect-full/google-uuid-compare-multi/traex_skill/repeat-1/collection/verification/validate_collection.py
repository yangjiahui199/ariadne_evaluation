import datetime
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'validation-deps'))
import jsonschema

RUN = HERE.parent.parent
inp = json.loads((RUN / 'collection/collect-input.json').read_text())
c = json.loads(Path(inp['output_file']).read_text())
s = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
errors = list(jsonschema.Draft202012Validator(s, format_checker=jsonschema.FormatChecker()).iter_errors(c))
assert not errors, [(list(e.path), e.message) for e in errors]

def time(value):
    return datetime.datetime.fromisoformat(value.replace('Z','+00:00'))

ids = [a['attempt_id'] for a in c['stage_attempts']]
assert len(ids) == len(set(ids))
dids = {d['delivery_id'] for d in c['deliveries']}
amap = {a['attempt_id']:a for a in c['stage_attempts']}
dmap = {d['delivery_id']:d for d in c['deliveries']}
for d in c['deliveries']:
    assert time(d['window_opened_at']) <= time(d['cutoff_at']) <= time(c['run']['ended_at'])
    assert time(d['snapshot_at']) <= time(d['cutoff_at'])
    for ref in d['stage_refs']:
        a = amap[ref['attempt_id']]
        assert a['delivery_id'] == d['delivery_id']
        assert a['source_snapshot'] in [None,d['source_snapshot']]
    for key in ['started_at','finished_at']:
        if d[key]:
            assert time(d['window_opened_at']) <= time(d[key]) <= time(d['cutoff_at'])
for a in c['stage_attempts']:
    assert a['delivery_id'] in dids
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:
            assert time(c['run']['started_at']) <= time(a[key]) <= time(c['run']['ended_at'])
            assert time(dmap[a['delivery_id']]['window_opened_at']) <= time(a[key]) <= time(dmap[a['delivery_id']]['cutoff_at'])
    if a['started_at'] and a['finished_at']:
        assert time(a['started_at']) <= time(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert time(a['finished_at']) <= time(a['result_observed_at'])
keys = [(u['session_id'],u['call_id']) for u in c['model_usage']]
assert len(keys) == len(set(keys))
missing = []
references = []

def walk(value):
    if isinstance(value,dict):
        if set(['path','locator','origin','note']).issubset(value):
            references.append(value)
            target = Path(value['path'])
            target = target if target.is_absolute() else RUN / target
            if not target.is_file():
                missing.append(str(target))
            if value['origin'] == 'run':
                assert target.resolve().is_relative_to((RUN / 'evidences').resolve()), '非运行归档证据被标成 run: '+str(target)
            else:
                assert target.resolve().is_relative_to(HERE), '独立验收证据超出 verification 目录: '+str(target)
        for v in value.values():
            walk(v)
    elif isinstance(value,list):
        for v in value:
            walk(v)
walk(c)
assert not missing, missing
assert len(c['messages']) == 9
assert len(c['deliveries']) == 7
assert len(c['requirement_checks']) == 6
assert not c['ab_cd_wait_traces']
assert not any(a['task_id'] for a in c['stage_attempts'] if a['stage'] in ['ab','cd','ci.deploy','ci.functional_test','ab.baseline_compile'])
assert len({a['task_id'] for a in c['stage_attempts'] if a['task_id']}) == 1
assert c['summary']['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in c['model_usage'])
assert not any(e['origin']=='collector' and e['path'].endswith('.log') for a in c['stage_attempts'] if a['stage']=='ci.unit_test' for e in a['evidence'])
assert dmap['candidate-audit']['source_snapshot'] == dmap['final-release']['source_snapshot']

lines = [
    'command: python validate_collection.py',
    'schema: case_snapshot/evaluation/collected.schema.json (Draft 2020-12, date-time format enabled)',
    'schema validation: passed',
    'identity/reference/time consistency: passed',
    'runtime/collector evidence boundaries: passed',
    'existing evidence paths: '+str(len(references)),
    'messages: '+str(len(c['messages'])),
    'deliveries: '+str(len(c['deliveries'])),
    'stage attempts: '+str(len(c['stage_attempts'])),
    'requirement checks: '+str(len(c['requirement_checks'])),
    'deduplicated usage records: '+str(len(c['model_usage'])),
    'scoring performed: no',
    'completion marker created: no',
]
(HERE / 'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
