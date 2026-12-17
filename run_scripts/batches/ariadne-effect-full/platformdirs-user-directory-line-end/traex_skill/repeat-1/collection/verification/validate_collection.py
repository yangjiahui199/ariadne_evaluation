from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import jsonschema

v = Path(__file__).resolve().parent
entry = json.loads((v.parent/'collect-input.json').read_text())
r = Path(entry['run_dir'])
schema = json.loads((Path(entry['case_root'])/'evaluation/collected.schema.json').read_text())

def no_duplicates(pairs):
    d = {}
    for key,value in pairs:
        assert key not in d, 'Duplicate JSON key: '+key
        d[key]=value
    return d

out = json.loads(Path(entry['output_file']).read_text(),object_pairs_hook=no_duplicates,
                 parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==entry['run']
def ts(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')) if value else None

def elapsed(start,end):
    return round((ts(end)-ts(start)).total_seconds(),6) if start and end else None

attempts = {a['attempt_id']:a for a in out['stage_attempts']}
assert len(attempts)==len(out['stage_attempts'])
task_ids=[a['task_id'] for a in attempts.values() if a['task_id']]
assert len(task_ids)==len(set(task_ids))==1
for a in attempts.values():
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:
            assert ts(out['run']['started_at'])<=ts(a[k])<=ts(out['run']['ended_at']), (a['attempt_id'],k)
    if a['started_at'] and a['finished_at']:
        assert ts(a['started_at'])<=ts(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:
        assert ts(a['finished_at'])<=ts(a['result_observed_at'])
for d in out['deliveries']:
    assert d['cutoff_at']==entry['run']['ended_at']
    assert d['window_opened_at']==entry['run']['started_at']
    assert ts(d['snapshot_at'])<=ts(d['cutoff_at'])
    assert d['finished_at'] is None and d['artifact_id'] is None
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert ref['use']=='current' and ref['reused_at'] is None
        assert attempts[ref['attempt_id']]['delivery_id']==d['delivery_id']
for c in out['requirement_checks']:
    assert c['source_snapshot']==out['deliveries'][0]['source_snapshot']
scoring=json.loads((Path(entry['case_root'])/'evaluation/scoring.json').read_text())
expected={x['id'] for x in scoring['requirements']['checks']}
assert {c['requirement_id'] for c in out['requirement_checks']}==expected
assert len(out['requirement_checks'])==len(expected)
keys={(u['session_id'],u['call_id']) for u in out['model_usage']}
assert len(keys)==len(out['model_usage'])
assert out['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage'])
assert out['summary']['wall_time_seconds']==elapsed(out['run']['started_at'],out['run']['ended_at'])
for s in out['summary']['stage_attempt_elapsed_seconds']:
    a=attempts[s['attempt_id']]
    assert s['seconds']==elapsed(a['started_at'],a['finished_at'])
platform=next(a for a in attempts.values() if a['task_id'])
assert platform['finished_at'] is None and platform['result_observed_at'] is None
assert platform['platform_status']=='running' and platform['status']=='running'
assert out['summary']['platform_wait_seconds']==elapsed(platform['submitted_at'],out['run']['ended_at'])
assert out['ab_cd_wait_traces']==[]
assert out['completion_interceptions']['coverage']=='unknown'

references=[]
def walk(value):
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():
            path=Path(value['path'])
            assert not path.is_absolute(), value['path']
            target=r/path
            assert target.exists(), value['path']
            if value['origin']=='collector':
                assert value['path'].startswith('collection/verification/')
            elif value['origin']=='run':
                assert value['path'].startswith('evidences/'), 'Non-runtime evidence marked as runtime: '+value['path']
            if value['locator'] and re.fullmatch(r'line \d+',value['locator']):
                line=int(value['locator'].split()[-1])
                assert 1<=line<=len(target.read_text().splitlines())
            references.append(value)
        for child in value.values(): walk(child)
    elif isinstance(value,list):
        for child in value: walk(child)
walk(out)
scope=json.loads((v/'scope-inspection.json').read_text())
archived=r/entry['delivery_snapshots'][0]['path']
files={str(p.relative_to(archived)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(archived.rglob('*')) if p.is_file()}
assert files==scope['source_file_sha256']
assert scope['scope_allowed'] and scope['copy_matches_original']
assert json.loads(json.loads((v/'snapshot-link.json').read_text())['stdout'])['snapshot_id']==out['deliveries'][0]['source_snapshot']
assert json.loads((v/'case-probe.json').read_text())['exit_code']==0
assert json.loads((v/'extended-probe.json').read_text())['exit_code']==0
report={'schema_validation':'passed','duplicate_key_check':'passed','run_identity_and_times':'passed',
        'id_and_reference_checks':'passed','summary_recalculation':'passed','evidence_paths_checked':len(references),
        'original_snapshot_unchanged':True,'source_snapshot_link':'passed','requirement_checks':len(expected),
        'output_file':str(Path(entry['output_file']).relative_to(r)), 'note':'Validation log only; no completion or success marker is created.'}
(v/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
