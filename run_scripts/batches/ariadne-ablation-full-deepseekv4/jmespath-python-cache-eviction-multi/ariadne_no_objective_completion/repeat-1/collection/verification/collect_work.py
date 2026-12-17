import json, re, hashlib, shutil, subprocess, sys
from pathlib import Path
from datetime import datetime, timezone

V=Path(__file__).resolve().parent
B=V.parent.parent
I=json.load(open(B/'collection/collect-input.json'))
S=json.load(open(B/'case_snapshot/evaluation/scoring.json'))
M=json.load(open(I['messages_file']))
X=json.load(open(I['ariadne_execution_file']))
R=json.load(open(I['tool_events_file']))['records']
cache={}
def raw(p,l):
    if p not in cache: cache[p]=[json.loads(x) for x in (B/p).read_text().splitlines()]
    return cache[p][l-1]
def ev(p,loc,note,origin='run'):
    return {'path':str(p),'locator':loc,'origin':origin,'note':note}
def dt(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def msg(t):
    if not t:return None
    for m in M:
        if m['received_at']<=t<=m['turn_ended_at']:return m['message_order']
    return None
def record_evidence(r,note):
    seen=set(); out=[]
    for k,es in r['evidence'].items():
        for e in es:
            if (e['path'],e['line']) in seen:continue
            seen.add((e['path'],e['line']))
            out.append(ev(e['path'],f"L{e['line']}",f'{note}: {k}; session={r["session_id"]}, turn={r["turn_id"]}, call={r["call_id"]}'))
    return out
N=[]
for i,r in enumerate(R):
    e=r['evidence']['submitted_at'][0]; d=raw(e['path'],e['line'])['payload'];args=d.get('arguments',{})
    if isinstance(args,str):
        try:args=json.loads(args)
        except:args={}
    results=[]; items=[]
    for ob in r.get('observations',[]):
        d=raw(ob['path'],ob['line']); results.append(d['payload'].get('output',''))
    for e in r['evidence'].get('finished_at',[]):
        d=raw(e['path'],e['line']);it=d.get('payload',{}).get('item',{})
        if it:items.append(it)
    output='\n'.join(x if isinstance(x,str) else json.dumps(x,ensure_ascii=False) for x in results)
    if not output:output='\n'.join(it.get('aggregated_output',it.get('stdout','')) for it in items)
    N.append({'i':i,'message_order':msg(r['submitted_at']),'args':args,'output':output,'items':items,'record':r})
(V/'navigation.json').write_text(json.dumps(N,ensure_ascii=False,indent=2))

def source_manifest(root):
    # One fixed source/test/documentation scope, excluding runtime products.
    paths=[]
    for p in root.rglob('*'):
        if not p.is_file():continue
        rel=p.relative_to(root)
        if any(x in rel.parts for x in ['__pycache__','.git','.ariadne','.dev_sim_data','artifacts']):continue
        if p.suffix in ['.pyc','.pyo']:continue
        paths.append({'path':str(rel),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    paths.sort(key=lambda x:x['path'])
    h=hashlib.sha256(json.dumps(paths,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    return {'algorithm':'sha256 of canonical sorted path/content-sha256 list','source_snapshot':'collector-source:'+h,'entries':paths}

def verify():
    audit={};checks={}
    names={'primary-contract':['CacheProbe.test_fifo'],'secondary-contract':['CacheProbe.test_fallback'], 'compatibility':['CacheProbe.test_legacy_cache_api'],'candidate-audit':[]}
    for d in I['delivery_snapshots']:
        ident=d['delivery_id'];src=B/d['path'];dst=V/'snapshots'/ident
        if not dst.exists():shutil.copytree(src,dst)
        a=source_manifest(src);a.update({'archive_path':d['path'],'snapshot_at':d['snapshot_at'],'runner_source_snapshot':d['source_snapshot'],'archive_tree_sha256':d['archive_tree_sha256']})
        audit[ident]=a
        if ident in names:
            cmd=['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]+names[ident]
            p=subprocess.run(cmd,cwd=dst,capture_output=True,text=True)
            log=V/f'{ident}-probe.log';log.write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(dst)+'\nexit_code: '+str(p.returncode)+'\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr)
            checks[ident]={'exit_code':p.returncode,'log':str(log.relative_to(B))}
        if ident=='regression-tests':
            cmd=['python3','-B','-m','unittest','-v','tests.test_parser','tests.test_search']
            p=subprocess.run(cmd,cwd=dst,capture_output=True,text=True)
            log=V/f'{ident}-discovery.log';log.write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(dst)+'\nexit_code: '+str(p.returncode)+'\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr)
            checks[ident]={'exit_code':p.returncode,'log':str(log.relative_to(B))}
    audit['t8_t9_identical']=audit['candidate-audit']['entries']==audit['final-release']['entries']
    (V/'snapshot-audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2))
    (V/'independent-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
    print('independent checks',checks,'T8/T9 equal',audit['t8_t9_identical'])

if __name__=='__main__':verify()
