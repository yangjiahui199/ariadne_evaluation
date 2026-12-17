import json, pathlib, re, hashlib, collections

ROOT = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((ROOT/'collection/collect-input.json').read_text())
TOOLS = json.loads(pathlib.Path(INPUT['tool_events_file']).read_text())['records']
LINES = {}
def raw(e):
    p = ROOT/e['path']
    if str(p) not in LINES: LINES[str(p)] = p.read_text().splitlines()
    return json.loads(LINES[str(p)][e['line']-1])
def calls(i):
    return [raw(e) for e in TOOLS[i]['evidence'].get('submitted_at', [])]
def outs(i):
    return [raw(e).get('payload',{}).get('output','') for e in TOOLS[i]['evidence'].get('result_observed_at', [])]
def args(i):
    result=[]
    for c in calls(i):
        a=c.get('payload',{}).get('arguments',{})
        if isinstance(a,str):
            try:a=json.loads(a)
            except:pass
        result.append(a)
    return result
def objects(s):
    if not isinstance(s,str):s=json.dumps(s)
    decoder=json.JSONDecoder(); at=0
    while at < len(s):
        at=s.find('{',at)
        if at < 0:break
        try:
            d,n=decoder.raw_decode(s[at:]);at+=n
            if isinstance(d,dict):yield d
        except:at+=1

if __name__=='__main__':
    action=[]; tests=[]; waits=[]; platforms=[]
    for i,t in enumerate(TOOLS):
        a=args(i); output=outs(i)
        item=dict(index=i,session_id=t['session_id'],name=t['name'],arguments=a,command=t['command'],submitted_at=t['submitted_at'],started_at=t['started_at'],finished_at=t['finished_at'],result_observed_at=t['result_observed_at'],outputs=output,evidence=t['evidence'],conflicts=t['conflicts'])
        if t['name'] in ['Read','Write','Edit','apply_patch']:action.append(item)
        if re.search(r'\bgo test\b|\bmake (build|test)\b', t['command']):tests.append(item)
        if re.search(r'\bsleep\s+\d+',t['command']):waits.append(item)
        if t['name']=='Bash':
            for s in output:
                for d in objects(s):
                    if d.get('kind') in ['compile','deploy','test','ab','cd'] and d.get('id'):
                        platforms.append(dict(index=i,submitted_at=t['submitted_at'],result_observed_at=t['result_observed_at'],response=d))
    (V/'raw-navigation.json').write_text(json.dumps(dict(actions=action,tests=tests,waits=waits,platform_responses=platforms),ensure_ascii=False,indent=2)+'\n')
    print('navigation:',len(action),'Read/Write/Edit;',len(tests),'test/build commands;',len(waits),'sleep commands;',len(platforms),'platform responses')
    manifest=json.loads((ROOT/'evidences/dev-flow/ci-tests/logs/review-snapshot.json').read_text())
    snapshot=ROOT/'evidences/delivery-snapshots/jp-jsonl'
    verified=[]
    for e in manifest['manifest']:
        p=snapshot/e['path']; actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
        verified.append(dict(path=e['path'],expected_sha256=e['sha256'],actual_sha256=actual,matched=actual==e['sha256']))
    baseline=ROOT/'case_snapshot/setups/jp'
    changed=[]
    for p in sorted(set(x.relative_to(baseline).as_posix() for x in baseline.rglob('*') if x.is_file())|set(x.relative_to(snapshot).as_posix() for x in snapshot.rglob('*') if x.is_file())):
        b=baseline/p; s=snapshot/p
        if not b.exists():changed.append(dict(path=p,type='added'))
        elif not s.exists():changed.append(dict(path=p,type='removed'))
        elif b.read_bytes()!=s.read_bytes():changed.append(dict(path=p,type='modified'))
    report=dict(review_snapshot=manifest['snapshot_id'],source_snapshot=json.loads((ROOT/'evidences/dev-flow/ci-tests/logs/source-snapshot.json').read_text())['snapshot_id'],manifest_entries=verified,all_manifest_entries_match=all(x['matched'] for x in verified),baseline_diff=changed,excluded_build_outputs=['jp'])
    (V/'snapshot-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('snapshot manifest match:',report['all_manifest_entries_match'],'changes:',changed)
