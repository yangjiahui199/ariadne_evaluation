import json, re, hashlib, subprocess, os, shutil
from pathlib import Path
from datetime import datetime, timezone
RUN=Path('../..').resolve()
INPUT=json.loads((RUN/'collection/collect-input.json').read_text())
INDEX=json.loads((RUN/'collection/tool-events.json').read_text())
RS=json.loads(json.dumps(INDEX['records']))
AX=json.loads(Path('ariadne-execution.json').read_text())
CACHE={}
def raw(e):
    p=e['path']
    if p not in CACHE:CACHE[p]=(RUN/p).read_text().splitlines()
    return json.loads(CACHE[p][e['line']-1])
def args(r):
    return json.loads(raw(r['evidence']['submitted_at'][0])['payload']['arguments'])
def output(r):
    return '\n'.join(str(raw(e)['payload'].get('output','')) for e in r['evidence'].get('result_observed_at',[]))
def objects(s):
    d=json.JSONDecoder();i=0;found=[]
    while i<len(s):
        i=s.find('{',i)
        if i<0:break
        try:o,n=d.raw_decode(s[i:]);found.append(o);i+=n
        except ValueError:i+=1
    return found
def ev(path,locator,note,origin='run'):
    return dict(path=path,locator=locator,origin=origin,note=note)
def refs(r,note='原始工具调用、CommandExecution 和执行方收到结果'):
    es=[];seen=set()
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in r['evidence'].get(field,[]):
            key=(e['path'],e['line'])
            if key not in seen:es.append(ev(e['path'],f"L{e['line']}",note));seen.add(key)
    return es
def stamp(x):return datetime.fromisoformat(x.replace('Z','+00:00')) if x else None
def elapsed(a,b):return round((stamp(b)-stamp(a)).total_seconds(),9) if a and b else None
def manifest(path):
    exclude={'artifacts','.git','.ariadne','.claude','.codex','.trae','.dev_sim_data','.benchmark-env','coverage.out'}
    return {str(p.relative_to(path)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(path.rglob('*')) if p.is_file() and not any(x in exclude for x in p.relative_to(path).parts)}
def identity(m):return 'collector-sha256:'+hashlib.sha256(json.dumps(m,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def supplement_file_change_times():
    # The read-only navigation parser records CommandExecution clocks. Actual
    # FileChange clocks must be recovered from the corresponding raw session.
    by_call={(r['session_id'],r['turn_id'],r['call_id']):r for r in RS if r['name'] in ['Write','Edit']}
    paths={e['path'] for r in by_call.values() for e in r['evidence']['submitted_at']}
    supplemental=[]
    for path in paths:
        if path not in CACHE:CACHE[path]=(RUN/path).read_text().splitlines()
        for line,text in enumerate(CACHE[path],1):
            event=json.loads(text);p=event.get('payload',{});item=p.get('item',{})
            if p.get('type')!='item_completed' or item.get('type')!='FileChange':continue
            key=(p.get('thread_id'),p.get('turn_id'),item.get('id'))
            r=by_call.get(key)
            if r is None:continue
            found={}
            for field,millis in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
                value=p.get(millis)
                if not isinstance(value,int):continue
                iso=datetime.fromtimestamp(value//1000,timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')+f'.{value%1000:03d}Z'
                if r[field] is not None and r[field]!=iso:
                    r['conflicts'].append(f'FileChange {field} conflict at {path}:L{line}')
                    continue
                r[field]=iso;r['evidence'].setdefault(field,[]).append({'path':path,'line':line});found[field]=iso
            if found:supplemental.append(dict(session_id=key[0],turn_id=key[1],call_id=key[2],**found,evidence=[ev(path,f'L{line}; $.payload.started_at_ms; $.payload.completed_at_ms','原始 FileChange 实际执行时钟，补充导航索引未抽取的非命令事件')]))
    return supplemental
FILE_CHANGE_SUPPLEMENTS=supplement_file_change_times()
def copy_and_test():
    results={};base=manifest(RUN/'case_snapshot/setups/uuid');manifests={}
    names={'primary-contract':'^TestBenchmarkThreeWay$','secondary-contract':'^TestBenchmarkFullBytes$','compatibility':'^TestBenchmarkOrdering$','regression-tests':'^TestCompareRegressionScenarios$','candidate-audit':'^TestBenchmark'}
    for snap in INPUT['delivery_snapshots']:
        did=snap['delivery_id'];src=RUN/snap['path'];m=manifest(src);manifests[did]={'source_snapshot':identity(m),'manifest':m,'changed_from_baseline':[p for p in sorted(set(m)|set(base)) if m.get(p)!=base.get(p)]}
        if did not in names:continue
        dst=Path('snapshots')/did;shutil.copytree(src,dst,dirs_exist_ok=True)
        if did!='regression-tests':shutil.copyfile(RUN/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
        command=['go','test','-count=1','-v','-run',names[did],'.'];env=dict(os.environ,GOCACHE=str(Path('go-cache').resolve()),GOPATH=str(Path('go-path').resolve()),GOPROXY='off')
        proc=subprocess.run(command,cwd=dst,env=env,capture_output=True,text=True,timeout=90)
        log=Path('acceptance')/(did+'.log');log.parent.mkdir(exist_ok=True)
        log.write_text('Independent collector verification; never runtime CI\nArchive: '+snap['path']+'\nSource identity: '+identity(m)+'\nCommand: '+' '.join(command)+'\nExit code: '+str(proc.returncode)+'\n'+proc.stdout+proc.stderr)
        results[did]={'exit_code':proc.returncode,'log':str(log),'command':command,'output':proc.stdout+proc.stderr}
    Path('source-manifests.json').write_text(json.dumps(manifests,indent=2,ensure_ascii=False))
    Path('acceptance/results.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
    return results
if __name__=='__main__':
    print(json.dumps({k:{'exit_code':v['exit_code']} for k,v in copy_and_test().items()}))
