"""Read-only independent audit of the collected object and its source references."""
import calendar
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'validation-deps'))
from jsonschema import Draft202012Validator,FormatChecker

def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        assert k not in result,('duplicate JSON key',k)
        result[k]=v
    return result

def read_json(path):
    return json.loads(path.read_text(),object_pairs_hook=unique_pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))

entry=read_json(HERE.parent/'collect-input.json')
run_dir=Path(entry['run_dir'])
candidate_path=Path(entry['output_file'])
candidate=read_json(candidate_path)
schema=read_json(Path(entry['case_root'])/'evaluation/collected.schema.json')
Draft202012Validator(schema,format_checker=FormatChecker()).validate(candidate)
assert candidate['run']==entry['run']
scoring=read_json(Path(entry['case_root'])/'evaluation/scoring.json')
case=read_json(Path(entry['case_root'])/'case.json')
messages=read_json(Path(entry['messages_file']))
assert [m['message_order'] for m in candidate['messages']]==[m['order'] for m in case['messages']]
for actual,original in zip(candidate['messages'],messages):
    assert all(actual[k]==original[k] for k in ['message_order','sent_at','received_at','responded_at'])

def ns(s):
    if s is None:return None
    m=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,9}))?Z',s)
    assert m,s
    return calendar.timegm(time.strptime(m[1],'%Y-%m-%dT%H:%M:%S'))*10**9+int((m[2] or '').ljust(9,'0'))

def duration(start,end):
    return None if start is None or end is None else (ns(end)-ns(start))/10**9

attempts={a['attempt_id']:a for a in candidate['stage_attempts']}
assert len(attempts)==len(candidate['stage_attempts'])
deliveries={d['delivery_id']:d for d in candidate['deliveries']}
assert len(deliveries)==len(candidate['deliveries'])==len(scoring['deliveries'])
check_keys={(c['delivery_id'],c['requirement_id']) for c in candidate['requirement_checks']}
assert len(check_keys)==len(candidate['requirement_checks'])
assert check_keys=={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
for d in scoring['deliveries']:
    actual=deliveries[d['delivery_id']]
    assert actual['window_opened_at']==entry['run']['started_at']
    assert actual['cutoff_at']==entry['run']['ended_at']
    snapshot=next(s for s in entry['delivery_snapshots'] if s['delivery_id']==d['delivery_id'])
    assert actual['snapshot_at']==snapshot['snapshot_at']
    assert ns(actual['snapshot_at'])<=ns(actual['cutoff_at'])
    ids=[s['attempt_id'] for s in actual['stage_refs']]
    assert len(ids)==len(set(ids)) and all(i in attempts for i in ids)
    for ref in actual['stage_refs']:
        if ref['use']=='current':
            assert ref['reused_at'] is None and attempts[ref['attempt_id']]['delivery_id']==d['delivery_id']
    for check in candidate['requirement_checks']:
        if check['delivery_id']==d['delivery_id']:assert check['source_snapshot']==actual['source_snapshot']

navigation=read_json(Path(entry['tool_events_file']))
calls={(r['session_id'],r['turn_id'],r['call_id']):r for r in navigation['records']}
assert len(calls)==len(navigation['records'])
for a in attempts.values():
    assert a['delivery_id'] is None or a['delivery_id'] in deliveries
    assert a['message_order'] is None or a['message_order'] in {m['message_order'] for m in candidate['messages']}
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert ns(entry['run']['started_at'])<=ns(a[k])<=ns(entry['run']['ended_at'])
    if a['started_at'] and a['finished_at']:assert ns(a['started_at'])<=ns(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert ns(a['finished_at'])<=ns(a['result_observed_at'])
    refs=[a['parameters'].get('tool_event_ref')]+a['parameters'].get('action_refs',[])
    for ref in refs:
        if ref:
            assert (ref['session_id'],ref['turn_id'],ref['call_id']) in calls
            assert ref['scope'] in ['stage_command','command_container','action_sequence']
    for k in ['recovery_of','local_attempt_id','compiled_attempt_id']:
        if k in a['parameters']:assert a['parameters'][k] in attempts

evidence_count=0
def audit_evidence(obj):
    global evidence_count
    if isinstance(obj,dict):
        if set(obj)=={'path','locator','origin','note'}:
            evidence_count+=1
            path=run_dir/obj['path'];locator=obj['locator']
            assert path.is_file() and locator
            assert obj['path']!='collection/tool-events.json'
            assert not (obj['origin']=='run' and obj['path'].startswith('collection/'))
            if obj['origin']=='collector':
                assert path.resolve().is_relative_to(Path(entry['verification_dir']).resolve()),path
            content=path.read_text().splitlines()
            for start,end in re.findall(r'L(\d+)(?:-L?(\d+))?',locator):
                assert 1<=int(start)<=len(content)
                if end:assert int(start)<=int(end)<=len(content)
            if '$' in locator:
                parsed=(json.loads(content[int(re.search(r'L(\d+)',locator)[1])-1])
                        if path.suffix=='.jsonl' else read_json(path))
                for pointer in re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[\d+\])*',locator):
                    value=parsed
                    for key,index in re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]',pointer):
                        value=value[int(index)] if index else value[key]
        for v in obj.values():audit_evidence(v)
    elif isinstance(obj,list):
        for v in obj:audit_evidence(v)
audit_evidence(candidate)

# Recompute every summary entry independently from the written object.
summary=candidate['summary']
assert math.isclose(summary['wall_time_seconds'],duration(entry['run']['started_at'],entry['run']['ended_at']),abs_tol=1e-6)
for group,items,key,start,end in [
    ('message_response_seconds',candidate['messages'],'message_order','sent_at','responded_at'),
    ('delivery_elapsed_seconds',candidate['deliveries'],'delivery_id','started_at','finished_at'),
    ('stage_attempt_elapsed_seconds',candidate['stage_attempts'],'attempt_id','started_at','finished_at')]:
    expected={a[key]:duration(a[start],a[end]) for a in items}
    actual={a[key]:a['seconds'] for a in summary[group]}
    assert len(actual)==len(summary[group]) and actual.keys()==expected.keys()
    for identifier,value in actual.items():
        assert value is None if expected[identifier] is None else value is not None and math.isclose(value,expected[identifier],abs_tol=1e-6)

platforms=[a for a in candidate['stage_attempts'] if a['task_id']]
assert len({a['task_id'] for a in platforms})==len(platforms)
intervals=sorted((ns(a['submitted_at']),min(ns(a['finished_at'] or entry['run']['ended_at']),ns(entry['run']['ended_at']))) for a in platforms)
merged=[]
for start,end in intervals:
    if merged and start<=merged[-1][1]:merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
    else:merged.append((start,end))
expected_wait=sum(b-a for a,b in merged)/10**9
assert summary['platform_wait_seconds']==expected_wait
assert len({(u['session_id'],u['call_id']) for u in candidate['model_usage']})==len(candidate['model_usage'])
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in candidate['model_usage'])
report=dict(schema='passed',json_fields_and_evidence_locators='passed',reference_ids='passed',
            collector_evidence_files_under_verification='passed',
            all_summary_entries='passed',candidate_sha256=hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
            evidence_references_checked=evidence_count,platform_wait_seconds=expected_wait,
            platform_intervals=[dict(attempt_id=a['attempt_id'],task_id=a['task_id'],submitted_at=a['submitted_at'],
                                     finished_at=a['finished_at'],seconds=duration(a['submitted_at'],a['finished_at'])) for a in platforms])
report_path=HERE/(sys.argv[1] if len(sys.argv)>1 else 'repair-1-validation.json')
assert report_path.resolve().is_relative_to(HERE)
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
