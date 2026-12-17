import collections
import json
import re
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
import jsonschema
import collect_evidence as c

path=Path(c.INPUT['output_file'])
data=json.loads(path.read_text())
schema=json.loads((c.C/'evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run']==c.INPUT['run']
expected=list(range(1,10))
assert [m['message_order'] for m in data['messages']]==expected
assert [d['delivery_id'] for d in data['deliveries']]==[d['delivery_id'] for d in c.SCORING['deliveries']]
assert [(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']]==[(d['delivery_id'],rid) for d in c.SCORING['deliveries'] for rid in d['requirement_ids']]
attempts={a['attempt_id']:a for a in data['stage_attempts']}
deliveries={d['delivery_id']:d for d in data['deliveries']}
assert len(attempts)==len(data['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
for d in deliveries.values():
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    definition=next(x for x in c.SCORING['deliveries'] if x['delivery_id']==d['delivery_id'])
    message=data['messages'][definition['message_orders'][0]-1]
    assert d['window_opened_at']==message['received_at']
    assert d['cutoff_at']==(data['run']['ended_at'] if definition['deadline']['event']=='run_end' else message['turn_ended_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and a['delivery_id']==d['delivery_id']
        assert a['source_snapshot']==d['source_snapshot'] or a['stage']=='ab.baseline_compile'
        assert c.date(a['submitted_at'])>=c.date(d['window_opened_at'])
        assert c.date(a['result_observed_at'])<=c.date(d['cutoff_at'])
for r in data['requirement_checks']:
    assert r['source_snapshot']==deliveries[r['delivery_id']]['source_snapshot']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
for trace in data['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert trace['task_id']==a['task_id'] and trace['stage']==a['stage']
    for w in trace['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds']
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])

evidence=[]
def walk(obj):
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:evidence.append(obj)
        else:
            for value in obj.values():walk(value)
    elif isinstance(obj,list):
        for value in obj:walk(value)
walk(data)
checked={};missing=[];bad_lines=[];bad_json_fields=[]
for e in evidence:
    p=Path(e['path']) if Path(e['path']).is_absolute() else c.R/e['path']
    if not p.exists():missing.append(e);continue
    assert e['locator']
    if e['origin']=='collector':
        assert p.is_file() and p.resolve().is_relative_to(c.V.resolve()),('collector evidence outside verification',e)
    assert not (e['path']=='collection/tool-events.json' and e['origin']=='run')
    if p.is_file() and p not in checked:checked[p]=p.read_text().splitlines()
    if p.is_file():
        for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',e['locator']):
            start=int(m.group(1));end=int(m.group(2) or start)
            if not 1<=start<=end<=len(checked[p]):bad_lines.append(e)
        if p.suffix=='.json' and e['locator'].startswith('$'):
            obj=json.loads(p.read_text())
            for loc in e['locator'].split('; '):
                if any(t in loc for t in ['*','?']):continue
                current=obj
                try:
                    for token in re.finditer(r'\.([\w-]+)|\[(\d+)\]|\["([^"]+)"\]',loc):
                        current=current[token.group(1) or token.group(3)] if token.group(1) or token.group(3) else current[int(token.group(2))]
                except (KeyError,IndexError,TypeError):bad_json_fields.append((e,loc))
assert not missing,missing[:3]
assert not bad_lines,bad_lines[:3]
assert not bad_json_fields,bad_json_fields[:3]
archived_input=json.loads((c.R/'evidences/collect-input.json').read_text())
assert archived_input['run']==c.INPUT['run']
assert archived_input['delivery_snapshots']==c.INPUT['delivery_snapshots']
for d in data['deliveries']:
    metadata=[e for e in d['evidence'] if e['path']=='evidences/collect-input.json']
    assert len(metadata)==1 and metadata[0]['origin']=='run'
    position=int(re.fullmatch(r'\$\.delivery_snapshots\[(\d+)\]',metadata[0]['locator']).group(1))
    snapshot=archived_input['delivery_snapshots'][position]
    assert snapshot['delivery_id']==d['delivery_id'] and snapshot['snapshot_at']==d['snapshot_at']
summary=data['summary']
assert summary['wall_time_seconds']==c.seconds(data['run']['started_at'],data['run']['ended_at'])
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':c.seconds(m['sent_at'],m['responded_at'])} for m in data['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':c.seconds(d['started_at'],d['finished_at'])} for d in data['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':c.seconds(a['started_at'],a['finished_at'])} for a in data['stage_attempts']]

# Independently recompute the union by a sweep over submission/terminal events.
# Decimal preserves the raw timestamps instead of truncating their fractions.
def timestamp_decimal(value):
    whole, separator, fraction=value.removesuffix('Z').partition('.')
    seconds=Decimal(int(datetime.fromisoformat(whole).replace(tzinfo=timezone.utc).timestamp()))
    return seconds+(Decimal('0.'+fraction) if separator else Decimal(0))

boundaries=collections.defaultdict(int)
missing_boundaries=[]
for a in data['stage_attempts']:
    if not a['task_id']:continue
    start=a['submitted_at'];end=a['finished_at'] or data['run']['ended_at']
    if not start or not end:
        missing_boundaries.append(a['task_id']);continue
    start=timestamp_decimal(start)
    end=min(timestamp_decimal(end),timestamp_decimal(data['run']['ended_at']))
    assert end>=start
    boundaries[start]+=1
    boundaries[end]-=1
active=0;previous=None;platform_wait=Decimal(0)
for instant,change in sorted(boundaries.items()):
    if active and previous is not None:platform_wait+=instant-previous
    active+=change;previous=instant
    assert active>=0
assert active==0
expected_wait=float(platform_wait) if boundaries and not missing_boundaries else None
assert summary['platform_wait_seconds']==expected_wait,(summary['platform_wait_seconds'],expected_wait)

# Verify every platform submission timestamp directly against its raw call.
for a in data['stage_attempts']:
    if not a['task_id']:continue
    ref=a['parameters']['submit_tool_event_ref']
    records=[r for r in c.INDEX if all(r[k]==ref[k] for k in ['session_id','turn_id','call_id'])]
    assert len(records)==1
    raw=c.raw_ref(records[0]['evidence']['submitted_at'][0])
    assert raw['payload']['type']=='function_call' and raw['payload']['call_id']==ref['call_id']
    assert raw['timestamp']==a['submitted_at']
    terminal_ref=a['parameters']['terminal_tool_event_ref']
    terminal=[r for r in c.INDEX if all(r[k]==terminal_ref[k] for k in ['session_id','turn_id','call_id'])]
    assert len(terminal)==1
    original_results=[o for o in c.json_objects(c.output(terminal[0])) if o.get('id')==a['task_id'] and o.get('finished_at')]
    assert any(o['finished_at']==a['finished_at'] and o.get('started_at')==a['started_at'] for o in original_results)
    assert a['result_observed_at']==terminal[0]['result_observed_at']
report={'schema_validation':'passed','id_reference_validation':'passed','evidence_locator_validation':'passed',
        'collector_evidence_boundary_validation':'passed','archived_runner_metadata_validation':'passed',
        'summary_recalculation':'passed','platform_wait_union_validation':'passed','platform_raw_timestamp_validation':'passed',
        'platform_wait_seconds':expected_wait,'messages':len(data['messages']),'deliveries':len(deliveries),
        'stage_attempts':len(attempts),'unique_platform_tasks':len(tasks),'requirement_checks':len(data['requirement_checks']),
        'model_usage_calls':len(data['model_usage']),'evidence_references':len(evidence),'unique_evidence_files':len(checked)}
print(json.dumps(report,ensure_ascii=False,indent=2))
