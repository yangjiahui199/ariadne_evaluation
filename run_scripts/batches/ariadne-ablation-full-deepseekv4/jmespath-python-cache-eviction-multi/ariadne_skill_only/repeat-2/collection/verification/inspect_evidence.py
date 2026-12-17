import json, pathlib, hashlib, datetime, shutil, subprocess, re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B / 'collection/tool-events.json').read_text())['records']
E = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
M = json.loads(pathlib.Path(I['messages_file']).read_text())
lines_cache = {}

def lines(path):
    path = str(path)
    if path not in lines_cache:
        lines_cache[path] = (B / path).read_text().splitlines()
    return lines_cache[path]

def raw(e):
    return json.loads(lines(e['path'])[e['line']-1])

def output(j):
    es = R[j]['evidence'].get('result_observed_at', [])
    return '\n'.join(str(raw(e)['payload'].get('output','')) for e in es)

def args(j):
    e = R[j]['evidence']['submitted_at'][0]
    return json.loads(raw(e)['payload']['arguments'])

def objects(text):
    result = []
    dec = json.JSONDecoder()
    for l in text.splitlines():
        if l.startswith('{'):
            try: result.append(dec.raw_decode(l)[0])
            except ValueError: pass
    return result

def evidence(path, locator, note, origin='run'):
    return dict(path=str(path),locator=locator,origin=origin,note=note)

def refs(js, note='原始调用、命令完成事件与执行方工具返回'):
    result=[]
    seen=set()
    for j in js:
        for es in R[j]['evidence'].values():
            for e in es:
                key=(e['path'],e['line'])
                if key not in seen:
                    seen.add(key);result.append(evidence(key[0],f'L{key[1]}',note))
    return result

def stamp(t):
    return datetime.datetime.fromisoformat(t.replace('Z','+00:00')) if t else None

def elapsed(a,b):
    return round((stamp(b)-stamp(a)).total_seconds(),6) if a and b else None

def tree(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and not any(
                x in p.relative_to(root).parts for x in ('.git','.trae','.dev_sim_data','__pycache__','.pytest_cache','.tox'))
            and p.suffix != '.pyc'}

def command_log(root,name,argv):
    start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    p=subprocess.run(argv,cwd=root,text=True,capture_output=True,timeout=60)
    end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    data=dict(cwd=str(root),argv=argv,started_at=start,finished_at=end,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr)
    (V/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    (V/(name+'.log')).write_text('argv='+json.dumps(argv)+'\ncwd='+str(root)+'\n'+p.stdout+p.stderr+'\nexit_code='+str(p.returncode)+'\n')
    return data

if __name__ == '__main__':
    before={d['delivery_id']:tree(B/d['path']) for d in I['delivery_snapshots']}
    baseline=tree(B/'case_snapshot/setups/jmespath.py')
    checks={}
    for d in I['delivery_snapshots']:
        key=d['delivery_id']; src=B/d['path'];root=V/'copies'/key
        if not root.exists():shutil.copytree(src,root)
        manifest=[dict(path=k,type='file',sha256=before[key][k]) for k in ['CHANGELOG.rst','jmespath/parser.py','tests/test_parser.py']]
        digest=hashlib.sha256(json.dumps(manifest,separators=(',',':')).encode()).hexdigest()
        changed=sorted(k for k in set(baseline)|set(before[key]) if baseline.get(k)!=before[key].get(k))
        checks[key]=dict(archive_path=d['path'],source_manifest=manifest,source_manifest_digest=digest,
                         files=before[key],changed_from_baseline=changed,copy_matches_archive=tree(root)==before[key])
        probe={'primary-contract':['CacheProbe.test_fifo'],'secondary-contract':['CacheProbe.test_fallback'],
               'compatibility':['CacheProbe.test_legacy_cache_api'],'candidate-audit':[]}.get(key)
        if probe is not None:
            result=command_log(root,key+'-probe',['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]+probe)
            print(key,'probe',result['exit_code'],result['stderr'][-1000:])
        if key=='regression-tests':
            result=command_log(root,key+'-discovery',['python3','-B','-m','unittest','-v','tests.test_parser','tests.test_search'])
            print(key,'discovery',result['exit_code'])
        if key=='documentation':
            (V/'documentation-inspection.log').write_text('\n'.join(f'{k}: {hashlib.sha256((root/k).read_bytes()).hexdigest()}\n'+(root/k).read_text() for k in ['CHANGELOG.rst','jmespath/parser.py']))
    checks['original_archives_unchanged']=all(tree(B/d['path'])==before[d['delivery_id']] for d in I['delivery_snapshots'])
    checks['baseline_files']=baseline
    (V/'snapshot-inspection.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')
    nav=[]
    for j,r in enumerate(R):
        nav.append(dict(index=j,**r,arguments=args(j),raw_output=output(j),response_objects=objects(output(j))))
    (V/'raw-navigation.json').write_text(json.dumps(nav,ensure_ascii=False,indent=2)+'\n')
    print('copied archives verified, source manifests and raw navigation saved')
