import json, pathlib, re, hashlib, collections
from datetime import datetime
B = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
I = json.loads((B/'collection/collect-input.json').read_text())
R = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
cache = {}
def event(ref):
    p=ref['path']
    if p not in cache: cache[p]=(B/p).read_text().splitlines()
    return json.loads(cache[p][ref['line']-1])
def args(r):
    x=event(r['evidence']['submitted_at'][0])['payload'].get('arguments','{}')
    return json.loads(x) if isinstance(x,str) else x
def output(r):
    return '\n'.join(event(e)['payload'].get('output','') for e in r['evidence'].get('result_observed_at',[]))
def dt(s):return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def objects(text):
    decoder=json.JSONDecoder(); pos=0
    while pos<len(text):
        at=text.find('{',pos)
        if at<0:break
        try:x,n=decoder.raw_decode(text[at:]);yield x;pos=at+n
        except ValueError:pos=at+1
def refs(r,note='原始工具调用、CommandExecution 及返回'):
    seen=set();out=[]
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        for ref in r['evidence'].get(key,[]):
            k=(ref['path'],ref['line'])
            if k not in seen:
                seen.add(k);out.append({'path':k[0],'locator':f'L{k[1]}','origin':'run','note':note+'; '+key})
    return out

def enrich_file_changes():
    # The public navigation index intentionally covers CommandExecution only.
    # Recover FileChange timing from the same original sessions, without editing the index.
    by_key={(r['session_id'],r['turn_id'],r['call_id']):r for r in R}
    for s in I['sessions'][1:]:
        for line,txt in enumerate((B/s['path']).read_text().splitlines(),1):
            e=json.loads(txt);p=e['payload'];item=p.get('item',{})
            if e['type']!='event_msg' or p.get('type')!='item_completed' or item.get('type')!='FileChange':continue
            r=by_key.get((s['session_id'],p.get('turn_id'),item.get('id')))
            if r is None:continue
            for key,field in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                ms=p.get(field)
                if ms is not None:
                    from datetime import timezone
                    r[key]=datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                    r['evidence'][key]=[{'path':s['path'],'line':line}]
enrich_file_changes()
if __name__=='__main__':
    writes=[(i,r,args(r)['file_path']) for i,r in enumerate(R) if r['name'] in ['Write','Edit'] and '/workspace/src/' in args(r).get('file_path','')]
    first=writes[0];print('FIRST WRITE',first[0],first[1]['submitted_at'],first[1]['started_at'])
    manifest=json.loads((B/'case_snapshot/setups/context-replay/manifest.json').read_text())
    verified=[];incomplete=[]
    for ch in manifest['chunks']:
        expected=(B/'case_snapshot/setups/context-replay'/ch['path']).read_text().splitlines()
        covered={};evid=[];ob=None;calls=[]
        for i,r in enumerate(R):
            a=args(r)
            if r['name']!='Read' or not a.get('file_path','').endswith('/context-replay/'+ch['path']) or dt(r['submitted_at'])>=dt(first[1]['submitted_at']):continue
            if not a['file_path'].startswith(str(B/'workspace')):continue
            calls.append(i)
            o=output(r)
            for line in o.splitlines():
                m=re.match(r'^\s*(\d+)\t(.*)$',line)
                if m and 1<=int(m[1])<=len(expected) and m[2]==expected[int(m[1])-1]:covered[int(m[1])]=m[2]
            evid.extend(refs(r,'上下文正式材料正文读取；逐行与 case 正文核对'))
            ob=r['result_observed_at']
        good=len(covered)==len(expected)
        item={'chunk_id':ch['chunk_id'],'observed_at':ob,'evidence':evid}
        if good:verified.append(item)
        else:incomplete.append({'chunk_id':ch['chunk_id'],'calls':calls,'expected_lines':len(expected),'covered_lines':len(covered),'missing':[j for j in range(1,len(expected)+1) if j not in covered]})
    snapshots=list(objects(output(R[325])))
    review=next(x for x in snapshots if 'manifest' in x)
    snap=B/'evidences/delivery-snapshots/click-parameter-spec-context-stress'
    errors=[]
    for x in review['manifest']:
        p=snap/x['path']
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=x['sha256']:errors.append(x['path'])
    task_obs=collections.defaultdict(list)
    for i,r in enumerate(R):
        # Only actual platform create/get/status/metrics outputs, excluding reads and report writes.
        if r['name']!='Bash' or not re.search(r'dev_sim\s+(compile|deploy|test|ab|cd)\s+(create|get|status|metrics)\b',r['command']):continue
        for o in objects(output(r)):
            if isinstance(o,dict) and o.get('id') and o.get('kind') in ['compile','deploy','test','ab','cd']:
                task_obs[o['id']].append({'event_index':i,'observed_at':r['result_observed_at'],'response':o})
    audit={'first_write_event':first[0],'context_verified':verified,'context_incomplete':incomplete,'snapshot_manifest_mismatches':errors,'snapshot_response':snapshots,'platform_observations':dict(task_obs)}
    (V/'audit-results.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
    print('CONTEXT verified',len(verified),'incomplete',[(x['chunk_id'],x['covered_lines'],x['expected_lines']) for x in incomplete]);print('SNAPSHOT mismatches',errors)
    for tid,obs in task_obs.items():
        complete=[o for o in obs if o['response'].get('finished_at')]
        print('TASK',tid,'observations',len(obs),'create',obs[0]['event_index'],'terminal',[(o['event_index'],o['response']['status'],o['response'].get('started_at'),o['response'].get('finished_at'),o['observed_at']) for o in complete][:3])
    sleeps=[(i,r) for i,r in enumerate(R) if re.search(r'\bsleep\s+\d',r['command'])]
    print('SLEEPS',len(sleeps),collections.Counter(r['status'] for i,r in sleeps));print('UNKNOWN tools',[(i,r['name'],r['command'][:100]) for i,r in enumerate(R) if not r['result_observed_at']])
