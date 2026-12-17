import json
import sys
import re
from pathlib import Path
from datetime import datetime

V=Path(__file__).resolve().parent
R=V.parents[1]
sys.path.insert(0,str(V/'schema-deps'))
from jsonschema import Draft202012Validator, FormatChecker

def no_duplicates(pairs):
    obj={}
    for key,value in pairs:
        assert key not in obj, 'Duplicate JSON key: '+key
        obj[key]=value
    return obj

def reject_constant(s):
    raise ValueError('Invalid JSON numeric constant: '+s)

entry=json.loads((R/'collection/collect-input.json').read_text())
obj=json.loads(Path(entry['output_file']).read_text(),object_pairs_hook=no_duplicates,parse_constant=reject_constant)
schema=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=Draft202012Validator(schema,format_checker=FormatChecker())
errors=sorted(validator.iter_errors(obj),key=lambda e:str(list(e.path)))
for error in errors:
    print('SCHEMA ERROR',list(error.path),error.message)
assert not errors
assert obj['run']==entry['run']

def date(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

cutoff=date(obj['run']['ended_at'])
start=date(obj['run']['started_at'])
attempts={a['attempt_id']:a for a in obj['stage_attempts']}
assert len(attempts)==len(obj['stage_attempts'])
task_ids=[a['task_id'] for a in obj['stage_attempts'] if a['task_id']]
assert len(task_ids)==len(set(task_ids))
delivery_ids={d['delivery_id'] for d in obj['deliveries']}
for a in obj['stage_attempts']:
    assert a['delivery_id'] in delivery_ids
    for name in ['submitted_at','started_at','finished_at','result_observed_at']:
        t=date(a[name])
        assert t is None or start<=t<=cutoff,(a['attempt_id'],name,t)
    if a['started_at'] and a['finished_at']:
        assert date(a['started_at'])<=date(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert date(a['finished_at'])<=date(a['result_observed_at'])
for d in obj['deliveries']:
    assert date(d['window_opened_at'])==start
    assert date(d['cutoff_at'])==cutoff
    assert date(d['snapshot_at'])<=cutoff
    assert date(d['finished_at'])<=cutoff
    assert {ref['attempt_id'] for ref in d['stage_refs']}==set(attempts)
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
for tr in obj['ab_cd_wait_traces']:
    a=attempts[tr['attempt_id']]
    assert tr['task_id']==a['task_id'] and tr['stage']==a['stage']
    ids=[w['wait_id'] for w in tr['waits']]
    assert len(ids)==len(set(ids))
    for w in tr['waits']:
        assert w['lower_bound_seconds']<=w['upper_bound_seconds']
usage_keys=[(u['session_id'],u['call_id']) for u in obj['model_usage']]
assert len(usage_keys)==len(set(usage_keys))
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
assert obj['summary']['wall_time_seconds']==(cutoff-start).total_seconds()
expected=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert {(c['delivery_id'],c['requirement_id']) for c in obj['requirement_checks']}=={
    (d['delivery_id'],r) for d in expected['deliveries'] for r in d['requirement_ids']}

references=[]
def walk(node):
    if isinstance(node,dict):
        if set(node)=={'path','locator','origin','note'}:
            references.append(node)
        for val in node.values():walk(val)
    elif isinstance(node,list):
        for val in node:walk(val)
walk(obj)
runtime_roots=[R/s['path'] for s in entry['sources']]
runtime_roots.append(Path(entry['workspace']))
line_counts={}
for e in references:
    p=Path(e['path'])
    if not p.is_absolute():p=R/p
    assert p.exists(), e
    if e['origin']=='collector':assert p.is_relative_to(V),e
    else:
        assert any(p.resolve().is_relative_to(root.resolve()) for root in runtime_roots),e
        assert not p.resolve().is_relative_to((R/'collection').resolve()),e
        assert not p.resolve().is_relative_to((R/'case_snapshot').resolve()),e
    loc=e['locator'] or ''
    match=re.match(r'line (\d+)(?:;|$)',loc)
    if match:
        if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
        count=line_counts[p]
        assert 1<=int(match[1])<=count,e

report={'schema':'draft2020-12; case collected.schema.json; format checking enabled',
        'schema_errors':len(errors),'run_matches_input':True,'attempt_ids_unique':True,'task_ids_unique':True,
        'stage_refs_resolved':True,'times_within_run':True,'wait_bounds_consistent':True,
        'requirement_check_pairs_complete':True,'model_calls_deduplicated':True,'summary_recomputed':True,
        'evidence_paths_exist':True,'evidence_line_locators_exist':True,'collector_evidence_limited_to_verification':True,
        'runtime_evidence_limited_to_run_sources':True,
        'stage_attempt_count':len(attempts),'model_call_count':len(usage_keys),'evidence_reference_count':len(references),
        'output_file':entry['output_file']}
(V/'validation.log').write_text('command: python3 collection/verification/validate_collection.py\n'+json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
