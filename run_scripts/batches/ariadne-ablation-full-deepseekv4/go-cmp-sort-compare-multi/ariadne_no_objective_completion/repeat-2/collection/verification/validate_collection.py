import json,re,pathlib,datetime,collections
import jsonschema
from evidence_helpers import *
path=pathlib.Path(INPUT['output_file']);data=json.loads(path.read_text())
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(data)
errors=[];checks=collections.Counter()
def check(ok,msg):
    checks['checks']+=1
    if not ok:errors.append(msg)
def locate(obj,loc):
    # All plain JSON field locators are checked; query selectors also verify their identifying values.
    for part in loc.split(';'):
        part=part.strip()
        if not part.startswith('$'):continue
        if '[?(' in part:
            base,query=part.split('[?(',1)
            target=locate_one(obj,base)
            m=re.search(r'@\.(\w+)==(?:"([^"]+)"|(\d+))',query)
            if m:
                key=m[1];val=m[2] if m[2] is not None else int(m[3])
                if not any(x.get(key)==val for x in target):raise KeyError(part)
        else:locate_one(obj,part)
def locate_one(obj,loc):
    cur=obj
    for m in re.finditer(r'\.([\w]+)|\[(\d+)\]|\["([^"]+)"\]',loc[1:]):
        cur=cur[int(m[2])] if m[2] is not None else cur[m[1] or m[3]]
    return cur
evidence_count=0
def walk(obj):
    global evidence_count
    if isinstance(obj,dict):
        if all(k in obj for k in ['path','locator','origin','note']):
            evidence_count+=1;p=BASE/obj['path'];loc=obj['locator']
            check(p.is_file(),f'Not an evidence file: {p}')
            check(bool(loc),f'Missing locator: {p}')
            check('tool-events.json' not in obj['path'],'Index used as final evidence')
            if p.is_file() and loc:
                for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
                    n=len(lines(obj['path']));check(1<=int(m[1])<=n,f'Invalid line {loc}: {p}')
                    if m[2]:check(int(m[1])<=int(m[2])<=n,f'Invalid line range {loc}: {p}')
                if p.suffix in ['.json','.stdout'] and loc.startswith('$'):
                    try:locate(json.loads(p.read_text()),loc)
                    except Exception as exc:errors.append(f'JSON locator {loc}: {p}: {exc}')
                elif p.suffix=='.jsonl' and '$.' in loc:
                    selected=[int(m[1]) for m in re.finditer(r'\bL(\d+)',loc)]
                    for part in loc.split(';'):
                        part=part.strip()
                        if not part.startswith('$'):continue
                        found=False
                        for ln in selected:
                            try:locate(raw({'path':obj['path'],'line':ln}),part);found=True;break
                            except (KeyError,IndexError,TypeError):pass
                        check(found,f'JSONL field locator {part}: {p}: {selected}')
        for v in obj.values():walk(v)
    elif isinstance(obj,list):
        for v in obj:walk(v)
walk(data)
check(data['run']==INPUT['run'],'Run identity/status/times changed from input')
check([m['message_order'] for m in data['messages']]==list(range(1,10)),'Missing messages')
decl=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
check({d['delivery_id'] for d in data['deliveries']}=={d['delivery_id'] for d in decl},'Missing delivery')
check({(r['delivery_id'],r['requirement_id']) for r in data['requirement_checks']}=={(d['delivery_id'],r) for d in decl for r in d['requirement_ids']},'Missing requirement')
stages={s['attempt_id']:s for s in data['stage_attempts']}
check(len(stages)==len(data['stage_attempts']),'Duplicate attempts')
taskids=[s['task_id'] for s in stages.values() if s['task_id']]
check(len(taskids)==len(set(taskids)),'Duplicate platform task')
for d in data['deliveries']:
    dd=next(x for x in decl if x['delivery_id']==d['delivery_id']);m=data['messages'][dd['message_orders'][0]-1]
    check(d['window_opened_at']==m['received_at'],'Wrong window '+d['delivery_id'])
    check(d['cutoff_at']==(data['run']['ended_at'] if dd['deadline']['event']=='run_end' else m['turn_ended_at']),'Wrong cutoff '+d['delivery_id'])
    check(any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence']),'Missing external execution '+d['delivery_id'])
    for sr in d['stage_refs']:
        check(sr['attempt_id'] in stages,'Unknown stage ref')
        if sr['use']=='current':check(stages[sr['attempt_id']]['delivery_id']==d['delivery_id'],'Wrong current use')
for s in stages.values():
    for a,b in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if s[a] and s[b]:check(seconds(s[a],s[b])>=0,f'Inverted stage time {s["attempt_id"]} {a} {b}')
    if s['status']=='passed' and s['task_id']:
        check(s['platform_status']=='succeeded',f'{s["attempt_id"]}: passed business result conflicts with platform status')
        check(bool(s['finished_at'] and s['result_observed_at']),f'Passed platform task missing terminal evidence: {s["attempt_id"]}')
    if s['delivery_id']:
        d=next(d for d in data['deliveries'] if d['delivery_id']==s['delivery_id'])
        if s['submitted_at']:check(seconds(d['window_opened_at'],s['submitted_at'])>=0 and seconds(s['submitted_at'],d['cutoff_at'])>=0,'Stage outside delivery window '+s['attempt_id'])
        if s['status']=='passed' and s['stage']!='ab.baseline_compile':check(s['source_snapshot']==d['source_snapshot'],'Candidate mismatch '+s['attempt_id'])
        if s['result_observed_at']:check(seconds(s['result_observed_at'],data['run']['ended_at'])>=0,'Post-run observation '+s['attempt_id'])
    ref=s['parameters'].get('tool_event_ref')
    if ref:
        matched=[r for r in INDEX if (r['session_id'],r['turn_id'],r['call_id'])==(ref['session_id'],ref['turn_id'],ref['call_id'])]
        check(len(matched)==1,'Tool event identity mismatch '+s['attempt_id'])
        if matched and s['stage'] in ['ci.unit_test','ci.local_build']:
            r=matched[0];scope=local_stage_scope(r['command'])
            check(ref['scope']==scope,('direct stage command is not a mixed command_container: ' if scope=='stage_command' else 'mixed command must use command_container: ')+s['attempt_id'])
            check(s['parameters']['command']==r['command'],'Local command mismatch '+s['attempt_id'])
            check(s['submitted_at']==r['submitted_at'] and s['result_observed_at']==r['result_observed_at'],'Local submission/observation mismatch '+s['attempt_id'])
            check(s['parameters']['command_interval']=={k:r[k] for k in ['started_at','finished_at']},'Local original command interval mismatch '+s['attempt_id'])
            if scope=='stage_command':
                check(s['started_at']==r['started_at'] and s['finished_at']==r['finished_at'],'Direct stage command execution times omitted or altered '+s['attempt_id'])
            else:
                check(s['started_at'] is None and s['finished_at'] is None,'Mixed command interval assigned to internal action '+s['attempt_id'])

# Independently rebuild live platform observations from original tool outputs.
# Reading an old create/get/metrics archive is not a new platform observation.
live={}
for i,r in enumerate(INDEX):
    if not live_platform_call(r) or not r['result_observed_at'] or seconds(r['result_observed_at'],data['run']['ended_at'])<0:continue
    for x in json_objects(outputs(r)):
        if isinstance(x,dict) and x.get('kind') in ['compile','deploy','test','ab','cd'] and x.get('id') and x.get('status'):
            live.setdefault(x['id'],[]).append((r['result_observed_at'],i,x))
for s in stages.values():
    if not s['task_id']:continue
    rows=sorted(live.get(s['task_id'],[]),key=lambda row:datetime.datetime.fromisoformat(row[0].replace('Z','+00:00')))
    check(bool(rows),'Task lacks direct platform response '+s['attempt_id'])
    if not rows:continue
    check(s['platform_status']==rows[-1][2]['status'],'Task latest live status mismatch '+s['attempt_id'])
    check(s['parameters']['observations'][-1]['status']==rows[-1][2]['status'],'Recorded latest observation mismatch '+s['attempt_id'])
    terminals=[row for row in rows if row[2].get('request_id') and row[2].get('parameters') and row[2].get('finished_at') and row[2]['status'] in ['succeeded','failed','canceled']]
    if terminals:
        first=terminals[0]
        check(s['finished_at']==first[2]['finished_at'],'Platform finished_at differs from original response '+s['attempt_id'])
        check(s['started_at']==first[2]['started_at'],'Platform started_at differs from original response '+s['attempt_id'])
        check(s['result_observed_at']==first[0],'Terminal observation differs from original output '+s['attempt_id'])
    creates=[row for row in rows if row[2].get('request_id') and row[2].get('parameters') and re.search(r'\bdev_sim\s+'+row[2]['kind']+r'\s+create\b',INDEX[row[1]]['command']) and '--help' not in INDEX[row[1]]['command']]
    check(bool(creates),'Task creation evidence missing '+s['attempt_id'])
    if creates:check(s['submitted_at']==INDEX[creates[0][1]]['submitted_at'],'Task submission timestamp differs from original call '+s['attempt_id'])
for tr in data['ab_cd_wait_traces']:
    check(tr['attempt_id'] in stages and tr['task_id']==stages[tr['attempt_id']]['task_id'],'Bad wait link')
    for w in tr['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:check(w['lower_bound_seconds']<=w['upper_bound_seconds'],'Inverted wait bounds')
usage=data['model_usage'];check(len({(u['session_id'],u['call_id']) for u in usage})==len(usage),'Duplicate usage')
sm=data['summary']
check(sm['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in usage),'Token sum mismatch')
check(len(sm['stage_attempt_elapsed_seconds'])==len(stages),'Summary misses attempts')
for v in sm['stage_attempt_elapsed_seconds']:
    s=stages[v['attempt_id']];check(v['seconds']==seconds(s['started_at'],s['finished_at']),'Stage elapsed mismatch')
check(len(sm['message_response_seconds'])==9 and len(sm['delivery_elapsed_seconds'])==7,'Summary incomplete')
check(sm['wall_time_seconds']==seconds(data['run']['started_at'],data['run']['ended_at']),'Wall time mismatch')
for v in sm['message_response_seconds']:
    m=next(m for m in data['messages'] if m['message_order']==v['message_order'])
    check(v['seconds']==seconds(m['sent_at'],m['responded_at']),'Message elapsed mismatch')
for v in sm['delivery_elapsed_seconds']:
    d=next(d for d in data['deliveries'] if d['delivery_id']==v['delivery_id'])
    check(v['seconds']==seconds(d['started_at'],d['finished_at']),'Delivery elapsed mismatch')
intervals=sorted((s['submitted_at'],s['finished_at'] or data['run']['ended_at']) for s in stages.values() if s['task_id'] and s['submitted_at'])
merged=[]
for a,b in intervals:
    if not merged or a>merged[-1][1]:merged.append([a,b])
    else:merged[-1][1]=max(merged[-1][1],b)
check(sm['platform_wait_seconds']==sum(seconds(a,b) for a,b in merged),'Platform interval union mismatch')
check(data['completion_interceptions']['coverage']=='not_applicable' and not data['completion_interceptions']['events'],'Completion ablation coverage mismatch')
for c in (json.loads(l) for l in (BASE/'evidences/cli-invocations.jsonl').read_text().splitlines()):
    check(c['accepted'] and '--no-objective-runtime' in c['cli_options'],'Ablation CLI acceptance mismatch')
# Verify started/finished timestamps from raw CommandExecution event_msg payloads where present.
timing_count=0
for r in INDEX:
    for field,key in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        for loc in r['evidence'].get(field,[]):
            x=raw(loc);p=x.get('payload',{})
            if p.get('type')=='item_completed' and key in p:
                tm=datetime.datetime.fromtimestamp(p[key]/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                check(r[field]==tm,f'Raw timestamp mismatch: {r["call_id"]} {field}');timing_count+=1
result={'schema_valid':True,'checks':checks['checks'],'evidence_references_checked':evidence_count,'raw_command_times_checked':timing_count,'errors':errors,'output_file':str(path)}
(HERE/'checks/validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
