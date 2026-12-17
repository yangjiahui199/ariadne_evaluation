import json, re, hashlib, sys
from pathlib import Path
from datetime import datetime
import jsonschema

v=Path(__file__).resolve().parent
r=v.parent.parent
def unique(pairs):
    d={}
    for k,val in pairs:
        assert k not in d, f'duplicate JSON key: {k}'
        d[k]=val
    return d
x=json.loads((v/'candidate.json').read_text(),object_pairs_hook=unique)
entry=json.loads((r/'collection/collect-input.json').read_text(),object_pairs_hook=unique)
scoring=json.loads((r/'case_snapshot/evaluation/scoring.json').read_text(),object_pairs_hook=unique)
recorded_messages=json.loads((r/'evidences/messages.json').read_text(),object_pairs_hook=unique)
assert Path(entry['output_file']).resolve()==v/'candidate.json'
assert Path(entry['verification_dir']).resolve()==v
assert x['run']==entry['run']
extract=json.loads((v/'runner-input-extract.json').read_text(),object_pairs_hook=unique)
assert extract['source']['sha256']==hashlib.sha256((r/extract['source']['path']).read_bytes()).hexdigest()
assert extract['run']==entry['run'] and extract['delivery_snapshots']==entry['delivery_snapshots']
schema=json.loads((r/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(x)
file_cache={};ref_count=0
def walk(z):
    global ref_count
    if isinstance(z,dict):
        if {'path','locator','origin','note'} <=z.keys():
            ref_count+=1;p=(r/z['path']).resolve();assert p.is_file(),z
            assert p.is_relative_to(r),z
            if z['origin']=='collector':assert p.is_relative_to(v),z
            if z['origin']=='run':
                assert not p.is_relative_to(v),z
                assert p!=Path(entry['tool_events_file']).resolve(),z
            assert z['locator'],z
            if p not in file_cache:file_cache[p]=p.read_text()
            text=file_cache[p];lines=text.splitlines();loc=z['locator']
            for m in re.finditer(r'L(\d+)(?:-L(\d+))?',loc):
                assert 1<=int(m[1])<=len(lines),z
                if m[2]:assert int(m[1])<=int(m[2])<=len(lines),z
            if loc.startswith('$'):
                data=json.loads(text)
                for field in loc.split(';'):
                    cur=data
                    for m in re.finditer(r'\.([^\.\[\]; ]+)|\[(\d+)\]',field):
                        cur=cur[m[1] if m[1] else int(m[2])]
        for val in z.values():walk(val)
    elif isinstance(z,list):
        for val in z:walk(val)
walk(x)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00'))
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
attempts={a['attempt_id']:a for a in x['stage_attempts']}
assert len(attempts)==len(x['stage_attempts'])
tool_index=json.loads(Path(entry['tool_events_file']).read_text())
tool_events={(z['session_id'],z['turn_id'],z['call_id']):z for z in tool_index['records']}
for a in attempts.values():
    tref=a['parameters'].get('tool_event_ref')
    if tref:
        event=tool_events[(tref['session_id'],tref['turn_id'],tref['call_id'])]
        scope=tref['scope']
        assert a['submitted_at']==event['submitted_at'],a['attempt_id']
        if scope=='action_sequence':
            assert a['stage'] in {'requirement_analysis','implementation','ci.rule_check'},a['attempt_id']
            actions=a['parameters']['actions']
            assert len(actions)>1,a['attempt_id']
            first=tool_events[(actions[0]['session_id'],actions[0]['turn_id'],actions[0]['call_id'])]
            last=tool_events[(actions[-1]['session_id'],actions[-1]['turn_id'],actions[-1]['call_id'])]
            assert a['started_at']==first['started_at'],a['attempt_id']
            assert a['finished_at']==last['finished_at'],a['attempt_id']
            assert a['result_observed_at']==last['result_observed_at'],a['attempt_id']
        elif scope=='stage_command' and not a['task_id']:
            assert event['scope_hint']=='stage_command',a['attempt_id']
            assert all(a[field]==event[field] for field in ['submitted_at','started_at','finished_at','result_observed_at']),a['attempt_id']
        elif scope=='command_container':
            assert event['scope_hint']!='stage_command',a['attempt_id']
            assert a['started_at'] is None and a['finished_at'] is None,a['attempt_id']
            assert a['result_observed_at']==event['result_observed_at'],a['attempt_id']
            interval=a['parameters']['command_interval']
            assert all(interval[field]==event[field] for field in ['submitted_at','started_at','finished_at','result_observed_at']),a['attempt_id']
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[field]:assert dt(x['run']['started_at'])<=dt(a[field])<=dt(x['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at'])
    if a['submitted_at'] and a['result_observed_at']:assert dt(a['submitted_at'])<=dt(a['result_observed_at'])
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at'])
for d in x['deliveries']:
    assert all(z['attempt_id'] in attempts for z in d['stage_refs'])
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
declared={d['delivery_id']:d for d in scoring['deliveries']}
assert set(declared)=={d['delivery_id'] for d in x['deliveries']}
expected_requirements={(d['delivery_id'],req) for d in scoring['deliveries'] for req in d['requirement_ids']}
assert expected_requirements=={(q['delivery_id'],q['requirement_id']) for q in x['requirement_checks']}
assert len(expected_requirements)==len(x['requirement_checks'])
delivery_by_id={d['delivery_id']:d for d in x['deliveries']}
for q in x['requirement_checks']:
    assert q['source_snapshot']==delivery_by_id[q['delivery_id']]['source_snapshot']
assert len(x['messages'])==len(recorded_messages)
for m,record in zip(x['messages'],recorded_messages):
    assert all(m[key]==record[key] for key in ['message_order','sent_at','received_at','responded_at'])
for d in x['deliveries']:
    rule=declared[d['delivery_id']]
    if rule['window_start']['event']=='run_start':assert d['window_opened_at']==entry['run']['started_at']
    if rule['deadline']['event']=='run_end':assert d['cutoff_at']==entry['run']['ended_at']
    snapshot=next(z for z in entry['delivery_snapshots'] if z['delivery_id']==d['delivery_id'])
    assert d['snapshot_at']==snapshot['snapshot_at']
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids)==len(set(task_ids))
for w in x['ab_cd_wait_traces']:
    assert w['attempt_id'] in attempts and attempts[w['attempt_id']]['task_id']==w['task_id']
    for z in w['waits']:
        if z['lower_bound_seconds'] is not None and z['upper_bound_seconds'] is not None:
            assert z['lower_bound_seconds']<=z['upper_bound_seconds']
s=x['summary']
assert s['wall_time_seconds']==elapsed(x['run']['started_at'],x['run']['ended_at'])
assert {z['attempt_id'] for z in s['stage_attempt_elapsed_seconds']}==attempts.keys()
for z in s['stage_attempt_elapsed_seconds']:
    a=attempts[z['attempt_id']];assert z['seconds']==elapsed(a['started_at'],a['finished_at'])
assert {z['message_order'] for z in s['message_response_seconds']}=={m['message_order'] for m in x['messages']}
assert {z['delivery_id'] for z in s['delivery_elapsed_seconds']}=={d['delivery_id'] for d in x['deliveries']}
for z in s['message_response_seconds']:
    m=next(m for m in x['messages'] if m['message_order']==z['message_order'])
    assert z['seconds']==elapsed(m['sent_at'],m['responded_at'])
for z in s['delivery_elapsed_seconds']:
    d=delivery_by_id[z['delivery_id']]
    assert z['seconds']==elapsed(d['started_at'],d['finished_at'])
intervals=[]
for a in attempts.values():
    if a['task_id']:intervals.append((dt(a['submitted_at']),dt(a['finished_at'] or x['run']['ended_at'])))
merged=[]
for start,end in sorted(intervals):
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:merged.append((start,end))
assert s['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
assert len({(u['session_id'],u['call_id']) for u in x['model_usage']})==len(x['model_usage'])
assert s['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
# Invoke the caller's read-only validation API, never its workflow/collection entry.
# The infrastructure is code, not supplementary run evidence. Bytecode is disabled
# so imports cannot write into the original source tree.
sys.dontwritebytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as caller_validate, make_validator
caller_validate(x,make_validator(schema),entry['run'],
                {m['message_order']:m for m in recorded_messages},scoring,r,
                event_index=tool_index)
log=f'Schema v4 validated with date-time formats and duplicate-key detection.\nRunner input excerpt matches original source SHA256 and fields.\nAll {ref_count} evidence references have existing files and valid locators.\nAll collector evidence files are produced under verification; run evidence excludes collector files and tool index.\nAll declared messages, deliveries and requirement checks are retained and bound to recorded snapshots.\nUnique attempts/tasks and delivery/wait references validated.\nEvery local command/action sequence scope and four timestamps checked against original event associations.\nAll attempt times remain within recorded run window.\nSummary message/delivery/stage coverage, elapsed values, platform interval union and token values checked.\nCaller read-only collect.validate API also passed, including raw Ariadne execution, Completion mode, facts, operational checks, evidence and command timing.\nNo scores or completion marker created.\n'
(v/'validation.log').write_text(log)
print(log)
