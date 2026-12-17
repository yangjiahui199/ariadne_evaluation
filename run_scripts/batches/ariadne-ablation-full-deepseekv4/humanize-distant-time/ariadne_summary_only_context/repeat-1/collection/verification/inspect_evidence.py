import json, pathlib, sys, collections, functools, re
B=pathlib.Path(__file__).resolve().parents[2]
R=json.loads((B/'collection/tool-events.json').read_text())['records']
@functools.lru_cache(None)
def lines(path):
    return (B/path).read_text().splitlines()
def raw(r,field):
    vals=[]
    for e in r['evidence'].get(field,[]):
        vals.append((e,json.loads(lines(e['path'])[e['line']-1])))
    return vals
def output(r):
    return '\n'.join(v['payload'].get('output','') for e,v in raw(r,'result_observed_at'))
def clean(s): return re.sub(r'\x1b\[[0-9;]*m','',s)
if __name__=='__main__':
    for n in map(int,sys.argv[1:]):
        r=R[n]; print('\nINDEX',n,{k:v for k,v in r.items() if k not in ['evidence','observations']})
        for key in ['submitted_at','started_at','result_observed_at']:
            for e,v in raw(r,key): print(key,e,json.dumps(v,ensure_ascii=False)[:16000])
