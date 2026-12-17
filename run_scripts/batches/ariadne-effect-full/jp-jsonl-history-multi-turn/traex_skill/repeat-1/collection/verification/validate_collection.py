import collections
import datetime as dt
import json
from pathlib import Path
import re
import jsonschema

V=Path(__file__).resolve().parent
B=V.parents[1]
entry=json.loads((B/'collection/collect-input.json').read_text())
def no_duplicate_keys(pairs):
    out={}
    for k,value in pairs:
        assert k not in out, 'duplicate JSON key: '+k
        out[k]=value
    return out
d=json.loads(Path(entry['output_file']).read_text(),object_pairs_hook=no_duplicate_keys)
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
rules=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
assert d['run']==entry['run']
assert [m['message_order'] for m in d['messages']]==list(range(1,10))
assert [x['delivery_id'] for x in d['deliveries']]==[x['delivery_id'] for x in rules['deliveries']]
expected={(x['delivery_id'],req) for x in rules['deliveries'] for req in x['requirement_ids']}
actual=[(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']]
assert len(actual)==len(set(actual)) and set(actual)==expected
ids={a['attempt_id']:a for a in d['stage_attempts']}
assert len(ids)==len(d['stage_attempts'])
P=lambda s:dt.datetime.fromisoformat(s.replace('Z','+00:00'))
for a in d['stage_attempts']:
    ts=[a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert all(P(x)<=P(y) for x,y in zip(ts,ts[1:])),a['attempt_id']
    assert all(P(d['run']['started_at'])<=P(x)<=P(d['run']['ended_at']) for x in ts),a['attempt_id']
for i,m in enumerate(d['messages']):
    if i:assert P(m['sent_at'])>=P(d['messages'][i-1]['turn_ended_at'])
for delivery in d['deliveries']:
    assert P(delivery['window_opened_at'])<=P(delivery['snapshot_at'])<=P(delivery['cutoff_at'])
    if delivery['finished_at']:assert P(delivery['window_opened_at'])<=P(delivery['finished_at'])<=P(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in ids
        assert ref['use']=='current' and ref['reused_at'] is None
        assert ids[ref['attempt_id']]['delivery_id']==delivery['delivery_id']
task_ids=[a['task_id'] for a in d['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))==3
assert all(a['stage'] not in ['ci.deploy','ab','cd'] for a in d['stage_attempts'])
evidence_count=0
line_counts={}
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=x.keys():
            p=B/x['path']
            assert p.exists(),x['path']
            assert not Path(x['path']).is_absolute(),x['path']
            if x['origin']=='collector':assert x['path'].startswith('collection/verification/')
            if x['origin']=='run':assert x['path'].startswith('evidences/'), 'non-runtime evidence marked as runtime: '+x['path']
            if x['locator'] and re.fullmatch(r'L\d+',x['locator']) and p.is_file():
                if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                assert int(x['locator'][1:])<=line_counts[p],x
            evidence_count+=1
        for value in x.values():walk(value)
    elif isinstance(x,list):
        for value in x:walk(value)
walk(d)
assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
assert 'score' not in d and 'metrics' not in d
result=dict(output_file=entry['output_file'],schema_valid=True,duplicate_keys=False,message_records=len(d['messages']),delivery_records=len(d['deliveries']),requirement_records=len(d['requirement_checks']),stage_attempt_records=len(d['stage_attempts']),platform_task_records=len(task_ids),usage_records=len(d['model_usage']),evidence_references_checked=evidence_count,requirements=dict(collections.Counter(c['status'] for c in d['requirement_checks'])),checks=['run identity and runner message times','schema with formats','planned deliveries and exact requirement set','unique attempt/task/usage identifiers','stage references and source windows','actual attempt time ordering and cutoff','all evidence paths and numeric line bounds','summary token arithmetic'],limitations_retained=len(d['limitations']))
(V/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
result['checks'].append('evidence origin matches runtime archive or collector artifacts')
(V/'validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
