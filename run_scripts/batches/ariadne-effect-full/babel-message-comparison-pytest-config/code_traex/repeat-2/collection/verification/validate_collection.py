import json
import re
from datetime import datetime
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

V=Path(__file__).resolve().parent
R=V.parents[1]
I=json.loads((R/'collection/collect-input.json').read_text())
def unique_keys(pairs):
    out={}
    for k,v in pairs:
        assert k not in out,('duplicate JSON key',k)
        out[k]=v
    return out
C=json.loads(Path(I['output_file']).read_text(),object_pairs_hook=unique_keys,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
S=json.loads((Path(I['case_root'])/'evaluation/collected.schema.json').read_text())
errors=list(Draft202012Validator(S,format_checker=FormatChecker()).iter_errors(C))
assert not errors,[(list(e.path),e.message) for e in errors]
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def seconds(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None
run_start=dt(C['run']['started_at']);run_end=dt(C['run']['ended_at'])
assert C['run']==I['run']
attempts={a['attempt_id']:a for a in C['stage_attempts']}
assert len(attempts)==len(C['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks)==len(set(tasks))
deliveries={d['delivery_id']:d for d in C['deliveries']}
for d in deliveries.values():
    assert dt(d['cutoff_at'])<=run_end
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and attempts[ref['attempt_id']]['delivery_id']==d['delivery_id']
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert run_start<=dt(a[k])<=run_end,(a['attempt_id'],k)
    ts=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    assert ts==sorted(ts),(a['attempt_id'],ts)
for t in C['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']]
    assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    for w in t['waits']:
        lo=w['lower_bound_seconds'];hi=w['upper_bound_seconds']
        assert lo is None or hi is None or lo<=hi
for q in C['requirement_checks']:
    assert q['delivery_id'] in deliveries
    assert q['source_snapshot']==deliveries[q['delivery_id']]['source_snapshot']
assert len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage'])
assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])
assert C['summary']['wall_time_seconds']==seconds(C['run']['started_at'],C['run']['ended_at'])
for e in C['summary']['stage_attempt_elapsed_seconds']:
    a=attempts[e['attempt_id']]
    assert e['seconds']==seconds(a['started_at'],a['finished_at'])
evidence_count=0
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        for k,v in x.items():
            if k=='evidence':
                for e in v:
                    p=Path(e['path'])
                    if not p.is_absolute():p=R/p
                    assert p.exists(),str(p)
                    if e['origin']=='collector':assert p.is_relative_to(V)
                    if e['origin']=='run':assert p.is_relative_to(R/'evidences'),('non-runtime evidence marked as runtime',str(p))
                    evidence_count+=1
                    m=re.search(r'line (\d+)',e['locator'] or '')
                    if m:
                        n=int(m[1]);assert n<=sum(1 for _ in p.open()),(p,n)
            else:walk(v)
    elif isinstance(x,list):
        for y in x:walk(y)
walk(C)
report=dict(output_file=I['output_file'],schema_version=C['schema_version'],schema_errors=[],unique_keys=True,reference_and_time_checks='passed',evidence_paths_checked=evidence_count,deliveries=len(deliveries),stage_attempts=len(attempts),unique_platform_tasks=len(tasks),requirement_checks=len(C['requirement_checks']),model_usage_records=len(C['model_usage']),wait_records={t['stage']:len(t['waits']) for t in C['ab_cd_wait_traces']},completion_coverage=C['completion_interceptions']['coverage'],no_score_fields=True)
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
