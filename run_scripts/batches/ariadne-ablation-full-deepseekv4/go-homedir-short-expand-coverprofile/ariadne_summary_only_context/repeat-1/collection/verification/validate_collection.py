import json
import re
from pathlib import Path
from datetime import datetime
from decimal import Decimal
from jsonschema import Draft202012Validator, FormatChecker

V=Path(__file__).resolve().parent
B=V.parent.parent
inp=json.loads((B/'collection/collect-input.json').read_text())
output=Path(inp['output_file'])
def unique_object(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate key '+k)
        d[k]=v
    return d
data=json.loads(output.read_text(),object_pairs_hook=unique_object,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
errors=[]
for e in Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(data):
    errors.append('schema '+str(list(e.path))+' '+e.message)
refs=[]
def traverse(x):
    if isinstance(x,dict):
        if set(['path','locator','origin','note']).issubset(x):refs.append(x)
        else:
            for v in x.values():traverse(v)
    elif isinstance(x,list):
        for v in x:traverse(v)
traverse(data)
json_cache={}
line_counts={}
for e in refs:
    path=B/e['path'];loc=e['locator']
    if not path.is_file():errors.append('missing evidence file '+e['path']);continue
    if not loc:errors.append('missing locator '+e['path']);continue
    if e['path']=='collection/tool-events.json':errors.append('navigation index used as evidence')
    if e['origin']=='run' and e['path'].startswith('collection/'):errors.append('collector evidence labeled run '+e['path'])
    line_range=re.match(r'L(\d+)(?:-L?(\d+))?',loc)
    if line_range:
        start=int(line_range[1]);end=int(line_range[2] or line_range[1])
        if str(path) not in line_counts:line_counts[str(path)]=len(path.read_text().splitlines())
        length=line_counts[str(path)]
        if not (1<=start<=end<=length):errors.append(f'invalid lines {e["path"]} {loc} ({length})')
    elif '$' in loc:
        try:
            if str(path) not in json_cache:json_cache[str(path)]=json.loads(path.read_text())
            doc=json_cache[str(path)]
            for expression in loc.split(';'):
                expression=expression.strip();value=doc
                if not expression.startswith('$'):raise ValueError('unknown locator '+expression)
                for key,index in re.findall(r'\.([\w-]+)|\[(\d+)\]',expression[1:]):
                    value=value[key] if key else value[int(index)]
        except (ValueError,KeyError,IndexError,TypeError) as ex:errors.append(f'invalid JSON locator {e["path"]} {loc}: {ex}')
    else:errors.append('unrecognized locator '+e['path']+' '+loc)

def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None
stages={a['attempt_id']:a for a in data['stage_attempts']}
if len(stages)!=len(data['stage_attempts']):errors.append('duplicate attempt IDs')
tasks=[a['task_id'] for a in stages.values() if a['task_id']]
if len(tasks)!=len(set(tasks)):errors.append('duplicate platform task attempts')
for a in stages.values():
    times=[dt(a[k]) for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    if times!=sorted(times):errors.append('stage times out of order '+a['attempt_id'])
    if any(x>dt(data['run']['ended_at']) or x<dt(data['run']['started_at']) for x in times):errors.append('stage outside run '+a['attempt_id'])
for d in data['deliveries']:
    for ref in d['stage_refs']:
        if ref['attempt_id'] not in stages:errors.append('missing stage reference '+ref['attempt_id'])
    if d['cutoff_at'] and d['snapshot_at'] and dt(d['snapshot_at'])>dt(d['cutoff_at']):errors.append('snapshot after cutoff')
for t in data['ab_cd_wait_traces']:
    a=stages[t['attempt_id']]
    if a['task_id']!=t['task_id'] or a['stage']!=t['stage']:errors.append('wait association mismatch')
    ids=set()
    for w in t['waits']:
        if w['wait_id'] in ids:errors.append('duplicate wait ID')
        ids.add(w['wait_id'])
        low,high=w['lower_bound_seconds'],w['upper_bound_seconds']
        if low is not None and high is not None and low>high:errors.append('invalid wait bounds')
scoring=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
expected={(d['delivery_id'],rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
actual={(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}
if actual!=expected:errors.append('missing/extra requirement checks')
if len(actual)!=len(data['requirement_checks']):errors.append('duplicate requirement checks')
if {d['delivery_id'] for d in data['deliveries']}!={d['delivery_id'] for d in scoring['deliveries']}:errors.append('delivery mismatch')
for r in data['requirement_checks']:
    delivery=next(d for d in data['deliveries'] if d['delivery_id']==r['delivery_id'])
    if r['source_snapshot']!=delivery['source_snapshot']:errors.append('requirement not bound to delivery snapshot')
if data['run']!=inp['run']:errors.append('run identity/times/status changed')
usage_keys={(u['session_id'],u['call_id']) for u in data['model_usage']}
if len(usage_keys)!=len(data['model_usage']):errors.append('duplicate model calls')
s=data['summary']
if s['wall_time_seconds']!=elapsed(data['run']['started_at'],data['run']['ended_at']):errors.append('wall time mismatch')
if s['total_tokens']!=sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage']):errors.append('token sum mismatch')
# Compute platform wait from the same actual submission fields as the attempts.
# Decimal keeps sub-microsecond function_call timestamps intact.
def exact_timestamp(value):
    match=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',value)
    if match is None:raise ValueError('not a UTC timestamp: '+value)
    return Decimal(int(dt(match[1]+'Z').timestamp()))+Decimal('0.'+(match[2] or '0'))
platform_intervals=[]
platform_boundaries_known=True
for a in stages.values():
    if not a['task_id']:continue
    start=a['submitted_at'];end=a['finished_at'] or data['run']['ended_at']
    if not start or not end:
        platform_boundaries_known=False
        continue
    platform_intervals.append((exact_timestamp(start),min(exact_timestamp(end),exact_timestamp(data['run']['ended_at']))))
merged_intervals=[]
for start,end in sorted(platform_intervals):
    if not merged_intervals or start>merged_intervals[-1][1]:merged_intervals.append([start,end])
    else:merged_intervals[-1][1]=max(merged_intervals[-1][1],end)
expected_platform_wait=float(sum((end-start for start,end in merged_intervals),Decimal(0))) if platform_boundaries_known else None
if s['platform_wait_seconds']!=expected_platform_wait:errors.append(f'platform wait mismatch: {s["platform_wait_seconds"]}, expected {expected_platform_wait}')
for key,items,identifier in [('message_response_seconds',data['messages'],'message_order'),('delivery_elapsed_seconds',data['deliveries'],'delivery_id'),('stage_attempt_elapsed_seconds',data['stage_attempts'],'attempt_id')]:
    summaries=s[key]
    if {x[identifier] for x in items}!={x[identifier] for x in summaries}:errors.append('summary missing '+key)
    for item in items:
        x=next(v for v in summaries if v[identifier]==item[identifier])
        a,b=('sent_at','responded_at') if identifier=='message_order' else ('started_at','finished_at')
        if x['seconds']!=elapsed(item[a],item[b]):errors.append('summary elapsed mismatch '+str(item[identifier]))
report=dict(schema_valid=not any(e.startswith('schema ') for e in errors),evidence_references=len(refs),unique_evidence_files=len({e['path'] for e in refs}),
            time_and_reference_errors=errors,messages=len(data['messages']),deliveries=len(data['deliveries']),stage_attempts=len(data['stage_attempts']),requirements=len(data['requirement_checks']),
            platform_tasks=len(tasks),model_calls=len(data['model_usage']),completion_coverage=data['completion_interceptions']['coverage'],
            platform_wait_seconds=s['platform_wait_seconds'],expected_platform_wait_seconds=expected_platform_wait)
(V/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
raise SystemExit(bool(errors))
