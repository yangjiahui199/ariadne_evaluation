import json,pathlib,re,hashlib,collections,math
from datetime import datetime
import jsonschema
V=pathlib.Path(__file__).resolve().parent
I=json.load(open(V.parent/'collect-input.json'));R=pathlib.Path(I['run_dir']).resolve();P=pathlib.Path(I['output_file']);errors=[];counts=collections.Counter()
def check(ok,msg):
 if not ok:errors.append(msg)
def no_duplicates(pairs):
 d={}
 for k,v in pairs:
  if k in d:raise ValueError('duplicate JSON key '+k)
  d[k]=v
 return d
def strict_load(p):
 return json.loads(p.read_text(),object_pairs_hook=no_duplicates,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('invalid JSON constant '+x)))
D=strict_load(P);S=strict_load(R/'case_snapshot/evaluation/collected.schema.json');SC=strict_load(R/'case_snapshot/evaluation/scoring.json');T=strict_load(V.parent/'tool-events.json')['records'];cache={};jsoncache={};all_evidence=[]
for er in jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(D):errors.append('schema '+str(list(er.absolute_path))+': '+er.message)
def within(path,parent):
 try:path.relative_to(parent);return True
 except ValueError:return False
def lines(p):
 if p not in cache:cache[p]=p.read_text(errors='replace').splitlines()
 return cache[p]
def field(v,loc):
 for key,index in re.findall(r'\.([A-Za-z_][\w]*)|\[(\d+)\]',loc):v=v[key] if key else v[int(index)]
 return v
def walk(x,at='$'):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=set(x):all_evidence.append((at,x))
  for k,v in x.items():walk(v,at+'.'+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):walk(v,at+f'[{i}]')
walk(D)
for at,e in all_evidence:
 p=pathlib.Path(e['path']);p=(p if p.is_absolute() else R/p).resolve();counts['evidence_'+e['origin']]+=1
 check(p.is_file(),at+' evidence file missing: '+str(p))
 if e['origin']=='collector':check(within(p,V),at+' independent evidence outside verification: '+str(p))
 if e['origin']=='run':
  check(within(p,R),at+' original evidence outside this run: '+str(p));check(not within(p,V),at+' collector artifact marked origin=run')
 check(p!=(R/'collection/tool-events.json').resolve(),at+' navigation index used as evidence')
 check(bool(e['locator']),at+' missing evidence locator')
 if not p.is_file() or not e['locator']:continue
 loc=e['locator'];ls=lines(p)
 if loc.startswith('L'):
  for m in re.finditer(r'L(\d+)(?:-L?(\d+))?',loc):
   a=int(m[1]);b=int(m[2] or a);check(1<=a<=b<=len(ls),at+' invalid line range '+m.group()+' in '+str(p))
 elif not loc.startswith('$'):errors.append(at+' unsupported locator '+loc)
 if p.suffix=='.json' and loc.startswith('$'):
  if p not in jsoncache:jsoncache[p]=strict_load(p)
  for m in re.finditer(r'\$(?:\.[A-Za-z_][\w]*|\[\d+\])*',loc):
   try:field(jsoncache[p],m.group())
   except (KeyError,IndexError,TypeError):errors.append(at+' missing JSON field '+m.group()+' in '+str(p))
# Run, planned messages, delivery deadline and declared requirement checks.
check(D['run']==I['run'],'run identity/status/times differ from runner input')
M=strict_load(pathlib.Path(I['messages_file']));check(len(M)==len(D['messages']),'planned message coverage mismatch')
for m in D['messages']:
 src=next((x for x in M if x['message_order']==m['message_order']),None);check(src is not None,'unknown message order')
 if src:
  for k in ['sent_at','received_at','responded_at']:check(m[k]==src.get(k),'message '+str(m['message_order'])+' '+k+' differs from runner evidence')
check({x['delivery_id'] for x in D['deliveries']}=={x['delivery_id'] for x in SC['deliveries']},'declared delivery coverage mismatch')
for d in D['deliveries']:
 declared=next(x for x in SC['deliveries'] if x['delivery_id']==d['delivery_id']);req=[x for x in D['requirement_checks'] if x['delivery_id']==d['delivery_id']]
 check(collections.Counter(x['requirement_id'] for x in req)==collections.Counter(declared['requirement_ids']),'requirement check coverage mismatch')
 check(all(x['source_snapshot']==d['source_snapshot'] for x in req),'requirement check snapshot binding mismatch')
 if declared['deadline']['event']=='run_end':check(d['cutoff_at']==I['run']['ended_at'],'explicit run_end cutoff mismatch')
 snap=next(x for x in I['delivery_snapshots'] if x['delivery_id']==d['delivery_id']);check(d['snapshot_at']==snap['snapshot_at'],'snapshot timestamp differs from archived delivery')
 check(any(e['origin']=='collector' and (R/e['path']).resolve()==pathlib.Path(I['ariadne_execution_file']).resolve() for e in d['evidence']),'delivery lacks original external execution artifact citation')
# IDs, stage reuse, task deduplication and waits.
A={x['attempt_id']:x for x in D['stage_attempts']};check(len(A)==len(D['stage_attempts']),'duplicate attempt IDs')
for d in D['deliveries']:
 refs=d['stage_refs'];check(len({x['attempt_id'] for x in refs})==len(refs),'duplicate delivery stage refs')
 for ref in refs:
  check(ref['attempt_id'] in A,'dangling attempt ref '+ref['attempt_id'])
  if ref['use']=='current':check(ref['reused_at'] is None,'current stage has reuse timestamp')
 check({x['attempt_id'] for x in refs}=={a['attempt_id'] for a in A.values() if a['delivery_id']==d['delivery_id']},'delivery attempts not fully referenced')
taskids=[a['task_id'] for a in A.values() if a['task_id']];check(len(taskids)==len(set(taskids)),'platform task duplicated across attempts')
check(len(taskids)==6,'platform task evidence set changed')
for tr in D['ab_cd_wait_traces']:
 a=A.get(tr['attempt_id']);check(a is not None and a['task_id']==tr['task_id'] and a['stage']==tr['stage'],'wait task/attempt/stage association mismatch')
 ids=[w['wait_id'] for w in tr['waits']];check(len(ids)==len(set(ids)),'duplicate wait IDs')
 for w in tr['waits']:
  low,high=w['lower_bound_seconds'],w['upper_bound_seconds'];check(low is None or high is None or low<=high,'inverted wait bounds '+w['wait_id'])
# Recheck tool refs against original indexed function_call and original per-command payloads.
Tmap={(x['session_id'],x['turn_id'],x['call_id']):x for x in T}
def raw_line(path,line):return json.loads(lines((R/path).resolve())[line-1])
for a in A.values():
 par=a['parameters'];refs=[]
 if par.get('tool_event_ref'):refs.append(par['tool_event_ref'])
 if par.get('command_component_ref'):refs.append(par['command_component_ref'])
 refs+=par.get('action_sequence',[])
 for ref in refs:
  key=(ref['session_id'],ref['turn_id'],ref['call_id']);x=Tmap.get(key);check(x is not None,'tool ref does not exist: '+str(key))
  if x:
   submit=x['evidence'].get('submitted_at',[]);check(bool(submit),'tool ref lacks original submission evidence')
   for e in submit:
    z=raw_line(e['path'],e['line']);q=z.get('payload',{});check(q.get('type')=='function_call' and q.get('call_id')==ref['call_id'],'tool submission association mismatch')
   if ref is refs[0]:check(a['submitted_at']==x['submitted_at'],'stage submitted_at does not match actual function_call: '+a['attempt_id'])
   if par.get('command_interval') and ref==par.get('tool_event_ref'):
    for k in ['started_at','finished_at']:check(par['command_interval'][k]==x[k],'mixed command interval mismatch '+a['attempt_id']+' '+k)
# Validate all local command scopes from inspected business actions, not scope_hint alone.
scope_audit=strict_load(V/'scope-repair-audit.json')
for rec in scope_audit['all_local_commands']:
 a=A[rec['attempt_id']];ref=a['parameters'].get('tool_event_ref') or a['parameters'].get('command_component_ref')
 check(ref['scope']==rec['expected_scope'],'local command business scope mismatch '+a['attempt_id'])
 x=Tmap[(ref['session_id'],ref['turn_id'],ref['call_id'])]
 if ref['scope']=='stage_command':
  q=None
  for z in x['evidence'].get('finished_at',[]):
   event=raw_line(z['path'],z['line']);payload=event.get('payload',{});item=payload.get('item',{})
   if item.get('type')=='CommandExecution' and item.get('id')==ref['call_id'] and payload.get('turn_id')==ref['turn_id']:
    q=payload;break
  check(q is not None,'direct local stage lacks matching CommandExecution '+a['attempt_id'])
  if q:
   from datetime import timezone
   iso=lambda ms:datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
   check(a['started_at']==iso(q['started_at_ms']),'direct stage actual start missing/mismatch '+a['attempt_id'])
   check(a['finished_at']==iso(q['completed_at_ms']),'direct stage actual finish missing/mismatch '+a['attempt_id'])
  check(a['result_observed_at']==x['result_observed_at'],'direct stage result observation mismatch '+a['attempt_id'])
  check(a['parameters'].get('command_interval') is None,'direct stage retains mixed-container interval '+a['attempt_id'])
 else:
  check(a['started_at'] is None and a['finished_at'] is None,'mixed command claims exact subcommand times '+a['attempt_id'])
  check(bool(a['parameters'].get('command_interval')),'mixed command lacks original command interval '+a['attempt_id'])

# Recompute every summary field.
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b):return round((dt(b)-dt(a)).total_seconds(),6) if a and b and dt(b)>=dt(a) else None
for a in A.values():
 for k in ['submitted_at','started_at','finished_at','result_observed_at']:
  check(a[k] is None or dt(a[k])<=dt(D['run']['ended_at']),'stage time after run cutoff: '+a['attempt_id']+' '+k)
 if a['started_at'] and a['finished_at']:check(dt(a['finished_at'])>=dt(a['started_at']),'stage finish precedes start')
SUM=D['summary'];check(SUM['wall_time_seconds']==elapsed(I['run']['started_at'],I['run']['ended_at']),'wall time mismatch')
check(SUM['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in D['messages']],'message summary coverage/value mismatch')
check(SUM['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in D['deliveries']],'delivery summary coverage/value mismatch')
check(SUM['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']],'stage summary coverage/value mismatch')
intervals=sorted((dt(a['submitted_at']),dt(a['finished_at'] or I['run']['ended_at'])) for a in A.values() if a['task_id']);merged=[]
for b,e in intervals:
 if merged and b<=merged[-1][1]:merged[-1]=(merged[-1][0],max(e,merged[-1][1]))
 else:merged.append((b,e))
check(SUM['platform_wait_seconds']==round(sum((e-b).total_seconds() for b,e in merged),6),'deduplicated platform wait union mismatch')
usage=D['model_usage'];check(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'duplicate model usages');check(SUM['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage),'token summary mismatch')
check(SUM['total_tokens']==73076013,'audited raw model token total changed')
check(len({u['session_id'] for u in usage})==287,'archived model session coverage mismatch')
# Raw archives are unchanged, independent input evidence matches its source exactly.
fingerprints=strict_load(V/'repair-readonly-fingerprints.json')
for rel,digest in fingerprints.items():check(hashlib.sha256((R/rel).read_bytes()).hexdigest()==digest,'read-only input changed '+rel)
check((V/'runner-input-evidence.json').read_bytes()==(R/'collection/collect-input.json').read_bytes(),'independent runner input copy differs from source')
audit=strict_load(V/'snapshot-audit.json')
for rel,digest in audit['sha256'].items():check(hashlib.sha256((R/'evidences/delivery-snapshots/jp-jsonl'/rel).read_bytes()).hexdigest()==digest,'original delivered file changed '+rel)
# Modes and completion events are not inferred from the mere absence of events.
cli=[json.loads(l) for l in (R/'evidences/cli-invocations.jsonl').read_text().splitlines()];check(len(cli)==2 and all(x['accepted'] and '--no-objective-runtime' not in x['argv'] for x in cli),'CLI ablation facts changed')
check(D['completion_interceptions']['coverage']=='complete','enabled completion coverage changed');check(len(D['completion_interceptions']['events'])==1,'actual completion interception set changed')
for e in D['completion_interceptions']['events']:check(all(x['origin']=='run' for x in e['evidence']),'completion event cites collector artifacts')
report={'repair_attempt':2,'output_file':str(P),'schema_validation':'passed' if not any(e.startswith('schema ') for e in errors) else 'failed','full_validation':'passed' if not errors else 'failed','errors':errors,'evidence_count':len(all_evidence),'evidence_files':len(cache),'evidence_origins':dict(counts),'message_count':len(D['messages']),'delivery_count':len(D['deliveries']),'stage_attempt_count':len(A),'distinct_platform_task_count':len(taskids),'requirement_check_count':len(D['requirement_checks']),'model_usage_count':len(usage),'model_session_count':len({u['session_id'] for u in usage}),'total_tokens':SUM['total_tokens'],'runner_input_copy_matches_original':True,'readonly_fingerprints_verified':len(fingerprints),'output_sha256':hashlib.sha256(P.read_bytes()).hexdigest()}
(V/'repair-2-validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False));assert not errors,errors
