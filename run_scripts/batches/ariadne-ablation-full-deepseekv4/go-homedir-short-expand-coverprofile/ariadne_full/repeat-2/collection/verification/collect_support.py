import json, pathlib, re, datetime, hashlib, shutil, subprocess
from decimal import Decimal

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B/'collection/collect-input.json').read_text())
IDX = json.loads((B/'collection/tool-events.json').read_text())['records']
RAW = {}
def raw(path, line):
    if path not in RAW:
        RAW[path] = [json.loads(x) for x in (B/path).read_text().splitlines()]
    return RAW[path][line-1]
def refs(i, fields=None, note='原始调用、CommandExecution 与工具返回'):
    out=[]
    for k,zs in IDX[i]['evidence'].items():
        if fields and k not in fields: continue
        for z in zs:
            e={'path':z['path'],'locator':f"L{z['line']}",'origin':'run','note':note+'；'+k}
            if e not in out:out.append(e)
    return out
def call(i):
    z=IDX[i]['evidence']['submitted_at'][0]
    return raw(z['path'],z['line'])
def args(i):
    p=call(i)['payload'];a=p.get('arguments','{}')
    try:return json.loads(a) if isinstance(a,str) else a
    except json.JSONDecodeError:return {'raw':a}
def outputs(i):
    return [(z,raw(z['path'],z['line'])) for z in IDX[i]['evidence'].get('result_observed_at',[])]
def output(i):return '\n'.join(str(d['payload'].get('output','')) for z,d in outputs(i))
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def utc_seconds(s):
    """Parse recorded UTC timestamps without discarding fractional digits."""
    m=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',s)
    if not m:raise ValueError('Unsupported recorded UTC timestamp: '+s)
    whole=datetime.datetime.strptime(m.group(1),'%Y-%m-%dT%H:%M:%S').replace(tzinfo=datetime.timezone.utc)
    return Decimal(int(whole.timestamp()))+Decimal('0.'+(m.group(2) or '0'))
def iso_ms(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def objects(s):
    dec=json.JSONDecoder();i=0
    while i<len(s):
        p=s.find('{',i)
        if p<0:break
        try:d,n=dec.raw_decode(s[p:]);i=p+n;yield d
        except json.JSONDecodeError:i=p+1
def validate_index():
    problems=[];verified=0
    for i,x in enumerate(IDX):
        c=call(i);p=c['payload'];cid=x['call_id']
        if p.get('call_id')!=cid:problems.append([i,'call association'])
        if c.get('timestamp')!=x['submitted_at']:problems.append([i,'submission timestamp'])
        for f in ['started_at','finished_at']:
            for z in x['evidence'].get(f,[]):
                d=raw(z['path'],z['line']);item=d.get('payload',{}).get('item',{})
                if item.get('type')=='CommandExecution':
                    key='started_at_ms' if f=='started_at' else 'completed_at_ms'
                    if item.get(key) is not None and iso_ms(item[key])!=x[f]:problems.append([i,f,'mismatch'])
        for z,d in outputs(i):
            if d['payload'].get('call_id')!=cid:problems.append([i,'output association'])
        verified+=1
    return {'records_verified':verified,'problems':problems}
def platforms():
    tasks={}
    for i,x in enumerate(IDX):
        for z,d in outputs(i):
            for o in objects(str(d['payload'].get('output',''))):
                if not isinstance(o,dict) or o.get('kind') not in ['compile','deploy','test','ab','cd'] or not o.get('id') or o.get('status') not in ['queued','running','succeeded','failed','canceled']:continue
                tasks.setdefault(o['id'],[]).append({'index':i,'timestamp':d['timestamp'],'path':z['path'],'line':z['line'],'response':o})
    return tasks
def probe():
    src=B/'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile';dst=V/'snapshot-copy'
    if not dst.exists():shutil.copytree(src,dst)
    env=dict(__import__('os').environ);env['GO111MODULE']='off';env['GOCACHE']=str(V/'go-cache')
    commands=[('coverage',['go','test','-count=1','-coverprofile='+str(V/'independent-coverage.out'),'.']),('build',['go','build','.']),('functional',['go','test','-count=1','-run','TestExpand','.'])]
    results=[]
    for name,cmd in commands:
        start=datetime.datetime.now(datetime.timezone.utc).isoformat();p=subprocess.run(cmd,cwd=dst,env=env,capture_output=True,text=True)
        log=V/(name+'.log');log.write_text('command: GO111MODULE=off '+' '.join(cmd)+'\ncwd: '+str(dst)+'\ncollector_started_at: '+start+'\nexit_code: '+str(p.returncode)+'\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr)
        results.append({'name':name,'exit_code':p.returncode,'log':str(log.relative_to(B))})
    shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
    cmd=['go','test','-count=1','-v','-run','^TestBenchmark','.'];p=subprocess.run(cmd,cwd=dst,env=env,capture_output=True,text=True)
    (V/'probe.log').write_text('command: GO111MODULE=off '+' '.join(cmd)+'\ncwd: '+str(dst)+'\nexit_code: '+str(p.returncode)+'\nstdout:\n'+p.stdout+'\nstderr:\n'+p.stderr)
    results.append({'name':'probe','exit_code':p.returncode,'log':'collection/verification/probe.log'})
    checks={}
    for name in ['homedir.go','homedir_test.go','LICENSE','README.md']:
        checks[name]={'sha256':hashlib.sha256((src/name).read_bytes()).hexdigest(),'copy_matches':(src/name).read_bytes()==(dst/name).read_bytes()}
    orig=(B/'case_snapshot/setups/go-homedir/homedir.go').read_text();cand=(src/'homedir.go').read_text()
    ea=args(105);checks['production_only_expand']=orig.replace(ea['old_string'],ea['new_string'])==cand
    ea=args(108);origtest=(B/'case_snapshot/setups/go-homedir/homedir_test.go').read_text();checks['test_additions_match_actual_edit']=origtest.replace(ea['old_string'],ea['new_string'])==(src/'homedir_test.go').read_text()
    checks['unchanged_docs']={n:(src/n).read_bytes()==(B/'case_snapshot/setups/go-homedir'/n).read_bytes() for n in ['LICENSE','README.md']}
    checks['archive_fixture_entries']=[str(p.relative_to(src)) for p in (src/'ci-fixtures').rglob('*')]
    bm=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())['manifest']
    checks['baseline_fixture_manifest']=[m for m in bm if m['path'].startswith('ci-fixtures/')]
    checks['initial_fixture_sha256']=hashlib.sha256((B/'case_snapshot/setups/ci-fixtures/coverage.out/retained.txt').read_bytes()).hexdigest()
    # Initial baseline, runtime diff comparison and end-of-run raw git status provide protection evidence.
    (V/'independent-inspection.json').write_text(json.dumps({'snapshot_path':str(src.relative_to(B)),'checks':checks,'results':results},ensure_ascii=False,indent=2)+'\n')
    return results
if __name__=='__main__':
    index=validate_index();ps=platforms();(V/'raw-platform-observations.json').write_text(json.dumps(ps,ensure_ascii=False,indent=2)+'\n')
    (V/'index-verification.json').write_text(json.dumps(index,indent=2)+'\n');print('index',index)
    for k,obs in ps.items():
        full=[o for o in obs if 'parameters' in o['response'] and 'created_at' in o['response']]
        final=[o for o in full if o['response']['status'] in ['succeeded','failed','canceled']]
        print(k,'observations',len(obs),'first full index',full[0]['index'] if full else None,'first terminal',final[0]['index'] if final else None,'last',obs[-1]['response']['status'])
    print('probe',probe())
