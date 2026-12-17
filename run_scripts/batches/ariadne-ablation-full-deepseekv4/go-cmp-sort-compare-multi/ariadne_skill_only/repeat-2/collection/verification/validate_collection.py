import sys,json,re
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent/'schema-libs'))
import jsonschema
V=Path(__file__).resolve().parent;R=V.parent.parent
d=json.loads((V/'candidate.json').read_text())
s=json.loads((R/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[{'path':list(e.path),'message':e.message} for e in jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker()).iter_errors(d)]
cache={};jsoncache={};evidence_count=0
def walk(x):
    global evidence_count
    if isinstance(x,dict):
        if set(['path','locator','origin','note'])<=set(x):
            evidence_count+=1;p=R/x['path'];loc=x['locator']
            if not p.exists():errors.append({'missing_evidence_path':str(p)})
            elif not loc:errors.append({'missing_locator':x})
            else:
                m=re.fullmatch(r'L(\d+)(?:-L?(\d+))?(?:;.*)?',loc)
                if m:
                    if p not in cache:cache[p]=len(p.read_text().splitlines())
                    if int(m[1])>cache[p] or (m[2] and int(m[2])>cache[p]):errors.append({'line_out_of_range':x,'lines':cache[p]})
        for v in x.values():walk(v)
    elif isinstance(x,list):
        for v in x:walk(v)
walk(d)
def dt(t):return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def delta(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
attempts={a['attempt_id']:a for a in d['stage_attempts']}
if len(attempts)!=len(d['stage_attempts']):errors.append('duplicate attempt IDs')
tasks=[a['task_id'] for a in attempts.values() if a['task_id']]
if len(set(tasks))!=len(tasks):errors.append('duplicate platform task attempts')
scoring=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
expected={(x['delivery_id'],rid) for x in scoring['deliveries'] for rid in x['requirement_ids']}
actual={(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}
if expected!=actual or len(actual)!=len(d['requirement_checks']):errors.append('requirement coverage mismatch')
if [m['message_order'] for m in d['messages']]!=list(range(1,10)):errors.append('message coverage mismatch')
if {x['delivery_id'] for x in d['deliveries']}!={x['delivery_id'] for x in scoring['deliveries']}:errors.append('delivery coverage mismatch')
for i,m in enumerate(d['messages']):
    cli=json.loads((R/f'evidences/commands/turn-{i+1:02d}.stdout').read_text())['result']
    if cli.get('status')!='success' or cli['turn']['seq']!=i+1:errors.append({'invalid_cli_terminal':i+1})
    if i and dt(m['sent_at'])<dt(d['messages'][i-1]['turn_ended_at']):errors.append({'dispatch_before_previous_ended':i+1})
for x in d['deliveries']:
    if dt(x['cutoff_at'])>dt(d['run']['ended_at']):errors.append({'deadline_after_run':x['delivery_id']})
    for ref in x['stage_refs']:
        if ref['attempt_id'] not in attempts:errors.append({'dangling_stage_ref':ref})
    for chk in d['requirement_checks']:
        if chk['delivery_id']==x['delivery_id'] and chk['source_snapshot']!=x['source_snapshot']:errors.append({'snapshot_mismatch':chk})
for a in attempts.values():
    timeline=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k] is not None]
    if timeline!=sorted(timeline):errors.append({'inconsistent_stage_times':a['attempt_id']})
    if a['started_at'] and a['finished_at'] and dt(a['finished_at'])<dt(a['started_at']):errors.append({'reversed_attempt':a['attempt_id']})
    if a['finished_at'] and a['result_observed_at'] and dt(a['result_observed_at'])<dt(a['finished_at']):errors.append({'observation_before_terminal':a['attempt_id']})
for tr in d['ab_cd_wait_traces']:
    if attempts[tr['attempt_id']]['task_id']!=tr['task_id']:errors.append('wait task mismatch')
    for w in tr['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None and w['lower_bound_seconds']>w['upper_bound_seconds']:errors.append({'wait_bound_conflict':w['wait_id']})
if d['summary']['wall_time_seconds']!=delta(d['run']['started_at'],d['run']['ended_at']):errors.append('walltime mismatch')
if [x['attempt_id'] for x in d['summary']['stage_attempt_elapsed_seconds']]!=list(attempts):errors.append('stage summary coverage mismatch')
for x in d['summary']['stage_attempt_elapsed_seconds']:
    a=attempts[x['attempt_id']]
    if x['seconds']!=delta(a['started_at'],a['finished_at']):errors.append('stage elapsed mismatch')
if d['summary']['total_tokens']!=sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage']):errors.append('token mismatch')
out=dict(schema_valid=not errors,errors=errors,evidence_references=evidence_count,messages=len(d['messages']),deliveries=len(d['deliveries']),requirement_checks=len(d['requirement_checks']),stage_attempts=len(attempts),unique_platform_tasks=len(tasks),model_usage_records=len(d['model_usage']),ab_cd_waits=sum(len(x['waits']) for x in d['ab_cd_wait_traces']),notes='Collector verification only; this file is not a completion marker and contains no scoring.')
(V/'validation.log').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(out,ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
