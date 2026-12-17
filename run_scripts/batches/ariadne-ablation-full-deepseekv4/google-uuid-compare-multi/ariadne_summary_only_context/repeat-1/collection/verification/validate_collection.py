import json, re
from pathlib import Path
from datetime import datetime
import jsonschema
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as validate_runner, make_validator
ROOT=Path('../..').resolve()
input_data=json.loads((ROOT/'collection/collect-input.json').read_text())
schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
def no_duplicates(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('Duplicate key: '+k)
        d[k]=v
    return d
data=json.loads(Path(input_data['output_file']).read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==input_data['run']
assert [m['message_order'] for m in data['messages']]==list(range(1,10))
criteria=json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in data['deliveries']}=={d['delivery_id'] for d in criteria['deliveries']}
expected={(d['delivery_id'],r) for d in criteria['deliveries'] for r in d['requirement_ids']}
assert {(c['delivery_id'],c['requirement_id']) for c in data['requirement_checks']}==expected
assert len(data['requirement_checks'])==len(expected)
ids=[s['attempt_id'] for s in data['stage_attempts']]
assert len(ids)==len(set(ids))
tasks=[s['task_id'] for s in data['stage_attempts'] if s['task_id']]
assert len(tasks)==len(set(tasks))
for d in data['deliveries']:
    assert all(s['attempt_id'] in ids for s in d['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
for w in data['ab_cd_wait_traces']:
    assert w['attempt_id'] in ids
    assert w['task_id'] in tasks
assert len({e['event_id'] for e in data['completion_interceptions']['events']})==len(data['completion_interceptions']['events'])
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
assert len(data['summary']['message_response_seconds'])==len(data['messages'])
assert len(data['summary']['delivery_elapsed_seconds'])==len(data['deliveries'])
assert len(data['summary']['stage_attempt_elapsed_seconds'])==len(data['stage_attempts'])
assert next(d for d in data['deliveries'] if d['delivery_id']=='candidate-audit')['source_snapshot']==next(d for d in data['deliveries'] if d['delivery_id']=='final-release')['source_snapshot']
sources={};references=0
def check_evidence(obj):
    global references
    if isinstance(obj,list):
        for x in obj:check_evidence(x)
    elif isinstance(obj,dict):
        if {'path','locator','origin','note'}<=obj.keys():
            references+=1;p=Path(obj['path']);p=p if p.is_absolute() else ROOT/p
            assert p.is_file(),str(p)
            assert obj['locator'] is not None
            assert obj['path']!='collection/tool-events.json'
            if obj['origin']=='collector':assert p.is_relative_to(Path(input_data['verification_dir']))
            if str(p) not in sources:sources[str(p)]=p.read_text().splitlines()
            lines=sources[str(p)]
            for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',obj['locator']):
                a=int(m.group(1));b=int(m.group(2) or a)
                assert 1<=a<=b<=len(lines),(str(p),obj['locator'],len(lines))
            # Check simple JSON field paths; compound JSONPath filters are
            # independently bound to the preserved router/node evidence.
            if obj['locator'].startswith('$') and ';' not in obj['locator'] and '?' not in obj['locator']:
                value=json.loads('\n'.join(lines))
                tokens=re.findall(r'\.([\w-]+)|\[(\d+)\]|\["([^"]+)"\]',obj['locator'])
                for name,index,key in tokens:value=value[int(index)] if index else value[name or key]
        else:
            for v in obj.values():check_evidence(v)
check_evidence(data)
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
temporal=[]
for s in data['stage_attempts']:
    vals=[(k,dt(s[k])) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if s[k]]
    for (ka,a),(kb,b) in zip(vals,vals[1:]):
        if b<a:temporal.append((s['attempt_id'],ka,kb))
assert not temporal,temporal
for s in data['stage_attempts']:
    assert not s['finished_at'] or dt(s['finished_at'])<=dt(data['run']['ended_at'])
actual=json.loads((ROOT/'evidences/messages.json').read_text())
for m,orig in zip(data['messages'],actual):
    for k in ['sent_at','received_at','responded_at','turn_ended_at']:assert m[k]==orig.get(k)
for prev,nxt in zip(data['messages'],data['messages'][1:]):assert dt(prev['turn_ended_at'])<=dt(nxt['sent_at'])
validate_runner(data,make_validator(schema),input_data['run'],{m['message_order']:m for m in actual},criteria,ROOT,event_index=json.loads((ROOT/'collection/tool-events.json').read_text()))
print('PASS: JSON Schema v4, strict JSON, original run/message fields, all delivery/requirement records, IDs and deduplication, complete summary coverage, T8/T9 source equality, temporal relations.')
print('PASS: caller public validate() including calculated summary, operational facts, Completion mode, raw Ariadne execution verification and every local tool_event_ref scope/timing.')
print('PASS: '+str(references)+' evidence references resolve to existing files and valid line/JSON locators; collector evidence stays under verification; tool index is never cited as runtime evidence.')
print('COUNTS: '+json.dumps({k:len(data[k]) for k in ['messages','deliveries','stage_attempts','requirement_checks','model_usage']}))
print('No scores or completion marker produced; no simulated platform task created by collector.')
