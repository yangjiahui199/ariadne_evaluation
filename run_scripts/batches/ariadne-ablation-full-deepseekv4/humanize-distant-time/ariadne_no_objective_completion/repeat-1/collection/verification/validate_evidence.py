import datetime as dt
import json
import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

V=Path(__file__).resolve().parent
B=V.parent.parent
doc=json.loads((V/'candidate.json').read_text())

@lru_cache(maxsize=None)
def lines(p):
    return (B/p).read_text().splitlines()

def walk(x):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys():
            yield x
        else:
            for v in x.values(): yield from walk(v)
    elif isinstance(x,list):
        for v in x: yield from walk(v)

origin_checks=0
origin_audit=[]
for e in walk(doc):
    p=(B/e['path']).resolve()
    assert p.is_file(),e
    if e['origin']=='run':
        # Raw archived evidence and the runner's result are runtime sources.
        # Collection inputs, generated indices and case definitions are not.
        assert p.is_relative_to((B/'evidences').resolve()) or p==(B/'result.json').resolve(),e
        assert not p.is_relative_to((B/'collection').resolve()),e
        assert not p.is_relative_to((B/'case_snapshot').resolve()),e
    else:
        assert e['origin']=='collector'
        assert p.is_relative_to((B/'collection/verification').resolve()),e
        assert p!=(V/'candidate.json').resolve(),e
    assert p!=(B/'collection/tool-events.json').resolve(),e
    origin_audit.append(dict(path=e['path'],locator=e['locator'],origin=e['origin']))
    origin_checks+=1
(V/'evidence-origin-audit.json').write_text(json.dumps(origin_audit,ensure_ascii=False,indent=2)+'\n')

checked=0
for e in walk(doc):
    loc=e['locator']
    if '$' not in loc: continue
    if e['path'].endswith('.jsonl'):
        line=int(re.search(r'L(\d+)',loc).group(1))
        obj=json.loads(lines(e['path'])[line-1])
    else:
        obj=json.loads((B/e['path']).read_text())
    for expression in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*',loc):
        current=obj
        for key,index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]',expression):
            current=current[key] if key else current[int(index)]
        checked+=1

audit=json.loads((V/'raw-event-audit.json').read_text())
time_checks=0
for r in audit:
    events=r['raw_command_events']
    if not events: continue
    starts=[];ends=[]
    for e in events:
        for key,dest in [('started_at_ms',starts),('completed_at_ms',ends)]:
            if e[key] is not None:
                dest.append(dt.datetime.fromtimestamp(e[key]/1000,dt.timezone.utc))
    for key,values in [('started_at',starts),('finished_at',ends)]:
        value=r['interval'][key]
        if value and values:
            t=dt.datetime.fromisoformat(value.replace('Z','+00:00'))
            assert t in values,(r['index'],key,value,values)
            time_checks+=1

run_messages=json.loads((B/'evidences/messages.json').read_text())
case=json.loads((B/'case_snapshot/case.json').read_text())
assert len(doc['messages'])==len(case['messages'])==len(run_messages)
assert all(m[k]==raw[k] for m,raw in zip(doc['messages'],run_messages) for k in ['message_order','sent_at','received_at','responded_at'])
assert doc['run']==json.loads((B/'collection/collect-input.json').read_text())['run']
assert (V/'collect-input-copy.json').read_bytes()==(B/'collection/collect-input.json').read_bytes()
assert doc['deliveries'][0]['finished_at'] is None
assert doc['completion_interceptions']['coverage']=='not_applicable'
assert not doc['completion_interceptions']['events']
assert not doc['ab_cd_wait_traces']
assert len({a['task_id'] for a in doc['stage_attempts'] if a['task_id']})==4
assert all(a['stage'] not in ['ab','cd'] for a in doc['stage_attempts'])

schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator(schema,format_checker=FormatChecker()).validate(doc)
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
assert {d['delivery_id'] for d in doc['deliveries']}=={d['delivery_id'] for d in scoring['deliveries']}
attempts={a['attempt_id']:a for a in doc['stage_attempts']}
assert len(attempts)==len(doc['stage_attempts'])
for delivery in doc['deliveries']:
    contract=next(d for d in scoring['deliveries'] if d['delivery_id']==delivery['delivery_id'])
    requirements=[r for r in doc['requirement_checks'] if r['delivery_id']==delivery['delivery_id']]
    assert len(requirements)==len(contract['requirement_ids'])
    assert {r['requirement_id'] for r in requirements}==set(contract['requirement_ids'])
    assert all(r['source_snapshot']==delivery['source_snapshot'] for r in requirements)
    for ref in delivery['stage_refs']:
        a=attempts[ref['attempt_id']]
        if ref['use']=='current':
            assert a['delivery_id']==delivery['delivery_id'] and ref['reused_at'] is None

def exact_timestamp(s):
    if s is None: return None
    whole,_,fraction=s[:-1].partition('.')
    value=dt.datetime.fromisoformat(whole).replace(tzinfo=dt.timezone.utc)
    return Decimal(int(value.timestamp()))+Decimal('0.'+(fraction or '0'))

def elapsed(a,b):
    return float(exact_timestamp(b)-exact_timestamp(a)) if a and b else None

start,end=exact_timestamp(doc['run']['started_at']),exact_timestamp(doc['run']['ended_at'])
for a in doc['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        t=exact_timestamp(a[key])
        assert t is None or start<=t<=end,(a['attempt_id'],key)
    if a['started_at'] and a['finished_at']:
        assert exact_timestamp(a['started_at'])<=exact_timestamp(a['finished_at'])

platform_intervals=sorted((exact_timestamp(a['submitted_at']),exact_timestamp(a['finished_at'] or doc['run']['ended_at'])) for a in doc['stage_attempts'] if a['task_id'])
unions=[]
for left,right in platform_intervals:
    assert start<=left<=right<=end
    if unions and left<=unions[-1][1]:
        unions[-1]=(unions[-1][0],max(unions[-1][1],right))
    else:
        unions.append((left,right))
recomputed=dict(
    wall_time_seconds=elapsed(doc['run']['started_at'],doc['run']['ended_at']),
    message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in doc['messages']],
    delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in doc['deliveries']],
    stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in doc['stage_attempts']],
    platform_wait_seconds=float(sum((right-left for left,right in unions),Decimal(0))),
    total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in doc['model_usage']),
    token_usage_complete=doc['summary']['token_usage_complete'])
assert doc['summary']==recomputed,(doc['summary'],recomputed)
assert len({(u['session_id'],u['call_id']) for u in doc['model_usage']})==len(doc['model_usage'])
assert {u['session_id'] for u in doc['model_usage']}=={u['session_id'] for u in json.loads((V/'usage-audit.json').read_text())}
assert all(u['totals_match'] for u in json.loads((V/'usage-audit.json').read_text()))

index=json.loads((B/'collection/tool-events.json').read_text())
by_call={(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
tool_refs=0
def validate_tool_refs(x):
    global tool_refs
    if isinstance(x,dict):
        if {'session_id','turn_id','call_id','scope'}<=x.keys():
            assert (x['session_id'],x['turn_id'],x['call_id']) in by_call
            assert x['scope'] in ['stage_command','command_container','action_sequence']
            tool_refs+=1
        if 'tool_event_ref' in x:
            ref=x['tool_event_ref']
            r=by_call[(ref['session_id'],ref['turn_id'],ref['call_id'])]
            source=x.get('command_interval',x)
            for key in ['submitted_at','started_at','finished_at','result_observed_at']:
                if key in source:
                    assert source[key]==r[key],(ref,key,source[key],r[key])
        if 'event_call_ref' in x:
            ref=x['event_call_ref']
            r=by_call[(ref['session_id'],ref['turn_id'],ref['call_id'])]
            for key in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert x[key]==r[key],(ref,key,x[key],r[key])
        for v in x.values(): validate_tool_refs(v)
    elif isinstance(x,list):
        for v in x: validate_tool_refs(v)
for a in doc['stage_attempts']:
    validate_tool_refs(a['parameters'])

with (V/'collection-validation.log').open('a') as f:
    f.write(f'Validated runtime versus collection provenance for all {origin_checks} evidence references\n')
    f.write(f'Validated {checked} actual JSON field locators and {time_checks} raw CommandExecution time conversions\n')
    f.write('All declared messages and requirement checks preserved; run identity and message times match runner evidence\n')
    f.write(f'Validated {tool_refs} tool references, all stage/delivery/requirement links and time windows\n')
    f.write('All summary fields recomputed independently with Decimal timestamp precision; platform_wait_seconds='+str(recomputed['platform_wait_seconds'])+'\n')
    f.write('Full schema validation passed; all usage IDs and archived usage coverage audited\n')
print('Validated',checked,'JSON locators;',time_checks,'raw command timestamps')
print('All summary fields match; platform_wait_seconds =',recomputed['platform_wait_seconds'])
