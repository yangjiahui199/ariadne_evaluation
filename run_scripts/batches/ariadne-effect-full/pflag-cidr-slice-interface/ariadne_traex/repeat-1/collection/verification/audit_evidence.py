import collections
import json
import pathlib
import re

V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
I=json.loads((R/'collection/collect-input.json').read_text())
calls=json.loads((V/'tool_calls.json').read_text())
usage=json.loads((V/'usage_records.json').read_text())
S=R/I['sessions'][0]['path']
events=[json.loads(l) for l in (S/'events.jsonl').read_text().splitlines()]
session_ids={x['session_id'] for x in I['sessions'][1:]}
refs=set()
def walk(x):
    if isinstance(x,dict):
        for k,v in x.items():
            if k in ['session_id','agent_session_id','thread_id'] and isinstance(v,str) and re.fullmatch(r'[0-9a-f-]{36}',v): refs.add(v)
            walk(v)
    elif isinstance(x,list):
        for v in x: walk(v)
for p in S.rglob('*.json'):
    try: walk(json.loads(p.read_text()))
    except Exception: pass
for j in events:walk(j)
sessions=[]
for s in sorted(session_ids):
    rows=[u for u in usage if u['session']==s]
    entry=next(x for x in I['sessions'] if x['session_id']==s)
    js=[json.loads(l) for l in (R/entry['path']).read_text().splitlines()]
    final_counts=[j['payload']['info']['total_token_usage'] for j in js if j.get('type')=='event_msg' and j.get('payload',{}).get('type')=='token_count']
    summed={k:sum(u['record']['payload']['usage'].get(k,0) for u in rows) for k in ['input_tokens','output_tokens','total_tokens']}
    sessions.append({'session_id':s,'path':entry['path'],'usage_records':len(rows),'distinct_calls':len({(u['record']['payload']['turn_id'],u['record']['payload']['response_id']) for u in rows}),'call_usage_sum':summed,'final_token_count':final_counts[-1] if final_counts else None,'agrees':bool(final_counts and all(summed[k]==final_counts[-1][k] for k in summed))})
sleep_calls=[]
for c in calls:
    if c['name']!='Bash':continue
    command=c['args']['command']
    requests=re.findall(r'\bsleep\s+(\d+)',command)
    if requests:sleep_calls.append({'path':c['path'],'line':c['line'],'result_line':c['result']['line'] if c['result'] else None,'requests':requests,'run_in_background':c['args'].get('run_in_background'),'call_at':c['at'],'result_at':c['result']['at'] if c['result'] else None,'task_ids':re.findall(r'\b(?:ab|cd)_[0-9a-f]+\b',command)})
audit={'sources':'Only collect-input sessions and this run evidences','declared_trae_session_count':len(session_ids),'referenced_trae_sessions':sorted(refs),'missing_referenced_sessions':sorted(refs-session_ids),'unreferenced_declared_sessions':sorted(session_ids-refs),'tool_call_count':len(calls),'unpaired_tool_calls':[{'path':c['path'],'line':c['line']} for c in calls if c['result'] is None],'parse_errors':json.loads((V/'parse_errors.json').read_text()),'events_count':len(events),'events_seq_contiguous':all(j.get('seq')==n for n,j in enumerate(events,1)),'first_event':{k:events[0].get(k) for k in ['type','created_at','seq']},'last_event':{k:events[-1].get(k) for k in ['type','created_at','seq']},'completion_gate_events':[{'line':n,'event':j} for n,j in enumerate(events,1) if j['type'].startswith('completion_gate.')],'sleep_calls':sleep_calls,'token_sessions':sessions,'token_calls_unique':len(usage)==len({(u['session'],u['record']['payload']['turn_id'],u['record']['payload']['response_id']) for u in usage}),'token_sums_match_all_final_counts':all(s['agrees'] for s in sessions)}
(V/'coverage-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in audit.items() if k not in ['sleep_calls','token_sessions','completion_gate_events','referenced_trae_sessions']},ensure_ascii=False,indent=2))
