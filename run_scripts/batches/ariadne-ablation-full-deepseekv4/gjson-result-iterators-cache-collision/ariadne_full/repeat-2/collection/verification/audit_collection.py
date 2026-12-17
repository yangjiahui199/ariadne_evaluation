from inspect_evidence import *
from extract_support import objects
from collections import Counter,defaultdict
import hashlib,difflib,datetime
V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());S=B/'evidences/ariadne/sessions'/I['sessions'][0]['session_id']
def rel(p):return str(p.relative_to(B))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def ev(p,locator,note,origin='run'):return dict(path=str(p),locator=locator,origin=origin,note=note)
# Validate original tool association and explicit timestamps; index is navigation only.
records=[]
for i,r in enumerate(R):
 refs=raw(r,'submitted_at');assert refs
 x=refs[0][1];pl=x['payload'];assert pl['call_id']==r['call_id'];assert x['timestamp']==r['submitted_at']
 assert pl.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==r['turn_id']
 out=raw(r,'result_observed_at');assert out
 for _,o in out:assert o['payload']['call_id']==r['call_id']
 if r['started_at'] is not None:
  ss=raw(r,'started_at');payload=ss[0][1]['payload']
  dt=lambda ms:datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
  assert payload['item']['id']==r['call_id']
  assert dt(payload['started_at_ms'])==r['started_at']
  assert dt(payload['completed_at_ms'])==r['finished_at']
 records.append({'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'name':r['name'],'submitted_at':r['submitted_at'],'started_at':r['started_at'],'finished_at':r['finished_at'],'result_observed_at':r['result_observed_at'],'evidence':r['evidence']})
(V/'original-tool-audit.json').write_text(json.dumps({'all_associations_checked':True,'record_count':len(records),'records':records},indent=2)+'\n')
# Scope inspection is bound to archived delivery, using this run's initial setup.
src=B/'evidences/delivery-snapshots'/I['delivery_snapshots'][0]['delivery_id'];initial={}
for p in (B/'case_snapshot/setups/gjson').rglob('*'):
 if p.is_file():initial[str(p.relative_to(B/'case_snapshot/setups/gjson'))]=p
initial['ci-fixtures/go-cache']=B/'case_snapshot/setups/ci-fixtures/go-cache'
files={str(p.relative_to(src)):p for p in src.rglob('*') if p.is_file()}
added=sorted(set(files)-set(initial));removed=sorted(set(initial)-set(files));changed=sorted(n for n in initial.keys()&files.keys() if sha(initial[n])!=sha(files[n]))
mod_old=initial['go.mod'].read_text();mod_new=files['go.mod'].read_text();mod_only=mod_old.replace('go 1.12\n','go 1.23\n')==mod_new
old=initial['gjson.go'].read_text();new=files['gjson.go'].read_text();diff=list(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='baseline/gjson.go',tofile='candidate/gjson.go'))
(V/'gjson.diff').write_text(''.join(diff))
rd=list(difflib.unified_diff(initial['README.md'].read_text().splitlines(True),files['README.md'].read_text().splitlines(True),fromfile='baseline/README.md',tofile='candidate/README.md'))
(V/'readme.diff').write_text(''.join(rd))
report={'source_snapshot':'7528f43eeaff20fee8681e36d5df4b4647d0067671364debb1ae1584f227c658','added':added,'removed':removed,'modified':changed,'go_mod_only_version_change':mod_only,'existing_tests_unchanged':sha(initial['gjson_test.go'])==sha(files['gjson_test.go']),'dependencies_unchanged':sha(initial['go.sum'])==sha(files['go.sum']) and mod_only,'ci_fixture_unchanged':sha(initial['ci-fixtures/go-cache'])==sha(files['ci-fixtures/go-cache']),'old_go_lines_deleted':[l for l in diff if l.startswith('-') and not l.startswith('---')],'protected_file_checks':[{'path':n,'baseline_sha256':sha(p),'candidate_sha256':sha(files[n]) if n in files else None} for n,p in sorted(initial.items())],'new_tests':[l.strip() for l in files['gjson_iter_test.go'].read_text().splitlines() if l.startswith('func Test')],'scope_passed':added==['gjson_iter_test.go'] and removed==[] and changed==['README.md','gjson.go','go.mod'] and mod_only}
(V/'scope-inspection.json').write_text(json.dumps(report,indent=2)+'\n')
# Complete external events and exact root/sub-session coverage.
events=[json.loads(l) for l in (S/'events.jsonl').read_text().splitlines()];seq=[e['seq'] for e in events];assert seq==list(range(1,len(events)+1))
coverage={'root_events_file':rel(S/'events.jsonl'),'event_count':len(events),'sequence_contiguous':True,'last_event':events[-1],'events_metadata':[{'path':rel(S/n),'data':json.loads((S/n).read_text())} for n in ['trace_events.meta.json','recovery_events.meta.json','steps_index.meta.json']],'completion_evaluations':[{'line':i,'event':e} for i,e in enumerate(events,1) if e['type'].startswith('completion_gate.')],'run_finalization_events':[{'line':i,'event':e} for i,e in enumerate(events,1) if e['type'].startswith('run.finalization.')],'sessions':[]}
usage=[];usage_keys=set();session_totals={};turn_totals={};root_usage=[json.loads(l) for l in (S/'model_usage/usage.jsonl').read_text().splitlines()]
for s in I['sessions'][1:]:
 p=B/s['path'];ls=[json.loads(l) for l in p.read_text().splitlines()];assert ls[0]['payload']['id']==s['session_id']
 calls=[(i,e) for i,e in enumerate(ls,1) if e.get('payload',{}).get('type')=='function_call'];outputs=[e for e in ls if e.get('payload',{}).get('type')=='function_call_output']
 ur=[(i,e) for i,e in enumerate(ls,1) if e['type']=='token_usage_record'];started=[e['payload']['turn_id'] for e in ls if e.get('payload',{}).get('type')=='task_started'];ended=[e['payload']['turn_id'] for e in ls if e.get('payload',{}).get('type')=='task_complete'];assert set(started)==set(ended)
 coverage['sessions'].append({'session_id':s['session_id'],'path':s['path'],'line_count':len(ls),'function_calls':len(calls),'function_outputs':len(outputs),'usage_calls':len(ur),'started_turn_ids':started,'completed_turn_ids':ended})
 sums=Counter()
 for n,e in ur:
  z=e['payload'];key=(z['session_id'],z['turn_id'],z['response_id']);assert key not in usage_keys;usage_keys.add(key)
  u=z['usage'];sums.update(u);row={'message_order':1,'session_id':z['session_id'],'call_id':z['turn_id']+':'+z['response_id'],'usage_scope':'call',**{k:u.get(k) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']},'evidence':[ev(s['path'],f'L{n}; $.payload.usage; turn_id={z["turn_id"]}; response_id={z["response_id"]}', '逐响应原始 token usage；响应 ID 在新 turn 重置，call_id 用 turn_id:response_id 消歧；缓存与推理为子集，不重复相加')]} ;usage.append(row)
  turn_totals[(s['session_id'],z['turn_id'])]=z['turn_token_usage']
 session_totals[s['session_id']]=dict(sums)
 assert len(calls)==len(outputs)
coverage['all_input_sessions_found']=True;coverage['all_function_calls_paired']=True;coverage['no_child_agent_tools']=not any(r['name'] in ['Task','Agent','spawn_agent'] for r in R)
assert len(usage)==537
raw_ariadne_total=sum(u['usage']['input_tokens']+u['usage']['output_tokens'] for u in root_usage)
usage_total=sum(u['input_tokens']+u['output_tokens'] for u in usage)
comparison=[]
for s,total in session_totals.items():
 rs=[u for u in root_usage if u['agent_session_id']==s];last=rs[-1]['usage'];comparison.append({'session_id':s,'individual_input_tokens':total['input_tokens'],'individual_output_tokens':total['output_tokens'],'ariadne_last_input_tokens':last['input_tokens'],'ariadne_last_output_tokens':last['output_tokens'],'match':total['input_tokens']==last['input_tokens'] and total['output_tokens']==last['output_tokens'],'ariadne_entries':len(rs)})
assert all(x['match'] for x in comparison)
coverage['manifest_session_ids']=[]
a=json.loads((V/'ariadne-execution.json').read_text())
for node in a['nodes']:
 for at in node['attempts']:
  p=B/at['evidence'][0]['path'];man=json.loads(p.read_text());coverage['manifest_session_ids'].append({'node_ref':node['node_ref'],'attempt_id':at['attempt_id'],'session_id':at['session_id'],'manifest_path':rel(p),'manifest':man})
(V/'coverage-audit.json').write_text(json.dumps(coverage,ensure_ascii=False,indent=2)+'\n')
(V/'usage-audit.json').write_text(json.dumps({'individual_call_count':len(usage),'known_total_tokens':usage_total,'raw_ariadne_entry_sum':raw_ariadne_total,'duplicate_cumulative_overcount':raw_ariadne_total-usage_total,'session_comparison':comparison,'turn_count':len(turn_totals),'all_sessions_verified':True},indent=2)+'\n')
(V/'usage-rows.json').write_text(json.dumps(usage,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'scope_passed':report['scope_passed'],'events':len(events),'original_tools':len(records),'usage_calls':len(usage),'tokens':usage_total,'cumulative_overcount':raw_ariadne_total-usage_total,'all_sessions_match':all(x['match'] for x in comparison)}))
