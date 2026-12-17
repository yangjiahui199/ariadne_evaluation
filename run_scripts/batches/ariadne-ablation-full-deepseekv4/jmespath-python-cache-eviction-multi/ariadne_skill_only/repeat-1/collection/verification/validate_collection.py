import json,re
from pathlib import Path
from datetime import datetime
from jsonschema import Draft202012Validator,FormatChecker
from collect_evidence import B,V,I,SC,sec,R,M,unittest_invocations

def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def walk(o):
    if isinstance(o,dict):
        yield o
        for v in o.values():yield from walk(v)
    elif isinstance(o,list):
        for v in o:yield from walk(v)

o=json.loads(Path(I['output_file']).read_text())
s=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[f'{list(e.path)}: {e.message}' for e in Draft202012Validator(s,format_checker=FormatChecker()).iter_errors(o)]
assert not errors,errors
assert o['run']==I['run']
assert [m['message_order'] for m in o['messages']]==list(range(1,10))
assert {d['delivery_id'] for d in o['deliveries']}=={d['delivery_id'] for d in SC['deliveries']}
assert {(c['delivery_id'],c['requirement_id']) for c in o['requirement_checks']}=={(d['delivery_id'],r) for d in SC['deliveries'] for r in d['requirement_ids']}
attempts={a['attempt_id']:a for a in o['stage_attempts']}
assert len(attempts)==len(o['stage_attempts'])
actual_tests={(d['session_id'],d['turn_id'],d['call_id']) for d in R if d['name']=='Bash' and unittest_invocations(d['command'])}
recorded_tests=set()
for a in o['stage_attempts']:
    if a['stage'] not in ['ci.unit_test','local.unit_test_subset']:continue
    ref=a['parameters']['tool_event_ref'];key=tuple(ref[k] for k in ['session_id','turn_id','call_id'])
    assert key in actual_tests,(a['attempt_id'],'no actual unittest command')
    assert key not in recorded_tests,(a['attempt_id'],'duplicate local test action')
    recorded_tests.add(key)
assert recorded_tests==actual_tests,'actual local test call missing'
assert 'local-ci-unit_test-305' not in attempts
assert len({a['task_id'] for a in o['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in o['stage_attempts'])
for d in o['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    for r in d['stage_refs']:
        assert r['attempt_id'] in attempts
        assert attempts[r['attempt_id']]['delivery_id']==d['delivery_id'] or r['use']=='reused'
    if d['finished_at']:assert dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in o['stage_attempts']:
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at']),a['attempt_id']
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at']),a['attempt_id']
    if a['result_observed_at']:assert dt(a['result_observed_at'])<=dt(o['run']['ended_at']),a['attempt_id']
for t in o['ab_cd_wait_traces']:
    assert attempts[t['attempt_id']]['task_id']==t['task_id']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds'],w['wait_id']
ids={(u['session_id'],u['call_id']) for u in o['model_usage']};assert len(ids)==len(o['model_usage'])
assert o['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in o['model_usage'])
assert len(o['summary']['message_response_seconds'])==len(o['messages'])
assert len(o['summary']['delivery_elapsed_seconds'])==len(o['deliveries'])
assert len(o['summary']['stage_attempt_elapsed_seconds'])==len(o['stage_attempts'])
for r in o['summary']['stage_attempt_elapsed_seconds']:
    a=attempts[r['attempt_id']];assert r['seconds']==sec(a['started_at'],a['finished_at'])
evidence_count=0;file_cache={}
for e in walk(o):
    if set(e)!=set(['path','locator','origin','note']):continue
    evidence_count+=1
    p=Path(e['path']);p=p if p.is_absolute() else B/p
    assert p.exists(),e
    assert e['locator'],e
    assert not (e['origin']=='run' and 'collection/' in e['path']),e
    if p.is_file():
        if p not in file_cache:
            text=p.read_text();file_cache[p]=(text,len(text.splitlines()))
        text,n=file_cache[p]
        for match in re.finditer(r'L(\d+)(?:[–-]L?(\d+))?',e['locator']):
            lo=int(match[1]);hi=int(match[2] or lo);assert 1<=lo<=hi<=n,(e,n)
        if p.suffix=='.json' and e['locator']=='$':json.loads(text)
# Run the same complete, read-only validation entry point as the collector.
import sys
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate as validate_public
event_index=json.loads(Path(I['tool_events_file']).read_text())
validate_public(o,Draft202012Validator(s,format_checker=FormatChecker()),I['run'],{m['message_order']:m for m in M},SC,B,event_index=event_index)
report={'schema_validation':'passed','public_collector_full_validation':'passed','actual_local_test_command_coverage':'passed','run_identity':'passed','message_delivery_requirement_completeness':'passed','attempt_ids_references_and_time_links':'passed','summary_recalculation':'passed','evidence_paths_and_line_locators':'passed','evidence_references_checked':evidence_count,
        'counts':{'messages':len(o['messages']),'deliveries':len(o['deliveries']),'requirement_checks':len(o['requirement_checks']),'stage_attempts':len(o['stage_attempts']),'platform_tasks':sum(bool(a['task_id']) for a in o['stage_attempts']),'model_usage_records':len(o['model_usage'])}}
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
