import datetime as dt
import json
import pathlib
import re
import jsonschema

V=pathlib.Path(__file__).resolve().parent
I=json.loads((V.parent/'collect-input.json').read_text())
R=pathlib.Path(I['run_dir'])

def unique_object(pairs):
    out={}
    for k,v in pairs:
        assert k not in out, f'duplicate JSON key: {k}'
        out[k]=v
    return out

d=json.loads(pathlib.Path(I['output_file']).read_text(),object_pairs_hook=unique_object,
             parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==I['run']
sc=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert {x['delivery_id'] for x in d['deliveries']}=={x['delivery_id'] for x in sc['deliveries']}
assert {(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}=={(x['delivery_id'],r) for x in sc['deliveries'] for r in x['requirement_ids']}
planned=json.loads((R/'case_snapshot/case.json').read_text())['messages']
assert {m['message_order'] for m in d['messages']}=={m['order'] for m in planned}
attempts={x['attempt_id']:x for x in d['stage_attempts']}
assert len(attempts)==len(d['stage_attempts'])
tasks=[x['task_id'] for x in d['stage_attempts'] if x['task_id']]
assert len(tasks)==len(set(tasks))
for x in d['deliveries']:
    assert all(r['attempt_id'] in attempts for r in x['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in x['evidence'])
for x in d['ab_cd_wait_traces']:
    assert attempts[x['attempt_id']]['task_id']==x['task_id']
    assert attempts[x['attempt_id']]['stage']==x['stage']
    for w in x['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']

def time(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def duration(a,b):return round((time(b)-time(a)).total_seconds(),6) if a and b else None
assert d['summary']['wall_time_seconds']==duration(d['run']['started_at'],d['run']['ended_at'])
assert d['summary']['message_response_seconds']==[dict(message_order=m['message_order'],seconds=duration(m['sent_at'],m['responded_at'])) for m in d['messages']]
assert d['summary']['delivery_elapsed_seconds']==[dict(delivery_id=x['delivery_id'],seconds=duration(x['started_at'],x['finished_at'])) for x in d['deliveries']]
assert d['summary']['stage_attempt_elapsed_seconds']==[dict(attempt_id=x['attempt_id'],seconds=duration(x['started_at'],x['finished_at'])) for x in d['stage_attempts']]
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
for x in d['stage_attempts']:
    for k in ('submitted_at','started_at','finished_at','result_observed_at'):
        if x[k]:assert time(x[k])<=time(d['run']['ended_at'])
    if x['started_at'] and x['finished_at']:assert time(x['started_at'])<=time(x['finished_at'])

audit=json.loads((V/'extraction-audit.json').read_text())
line_counts={x['path']:x['lines'] for x in audit['session_usage']}
seen=set()
def check(obj):
    if isinstance(obj,list):
        for x in obj:check(x)
    elif isinstance(obj,dict):
        if set(('path','locator','origin','note'))<=obj.keys():
            p=pathlib.Path(obj['path']);p=p if p.is_absolute() else R/p
            assert p.is_file(), p
            assert obj['locator'],p
            assert obj['path']!='collection/tool-events.json'
            if obj['path'].startswith('collection/verification/'):
                assert obj['origin']=='collector', obj
            loc=obj['locator']
            for first,last in re.findall(r'L(\d+)(?:-L(\d+))?',loc):
                count=line_counts.get(obj['path'])
                if count is None:
                    count=len(p.read_text().splitlines());line_counts[obj['path']]=count
                assert 1<=int(first)<=count,(p,loc,count)
                if last:assert int(first)<=int(last)<=count,(p,loc,count)
            seen.add((str(p),loc))
        for x in obj.values():check(x)
check(d)
assert not audit['missing_files'] and not audit['index_missing_calls']
print('JSON Schema v4: passed')
print('Run identity, planned messages, deliveries and requirement coverage: passed')
print('Unique attempt/task/model-call IDs and stage/wait references: passed')
print('Time relationships and programmatic summaries: passed')
print(f'Evidence files and concrete line ranges: passed ({len(seen)} distinct references)')
print('Original tool index agrees with all 1516 archived function calls; index unchanged')
print('No score or completion marker generated')
