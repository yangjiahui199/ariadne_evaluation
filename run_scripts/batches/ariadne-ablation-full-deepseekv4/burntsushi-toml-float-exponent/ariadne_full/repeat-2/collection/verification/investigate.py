import json, pathlib, re, collections
V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
I=json.load(open(B/'collection/collect-input.json'))
A=json.load(open(I['ariadne_execution_file']))
C=json.load(open(I['tool_events_file']))['records']
def read(p): return json.load(open(B/p))
def lines(p): return (B/p).read_text().splitlines()
def raw(c,field='result_observed_at'):
    refs=c['evidence'].get(field,[])
    return [(r, json.loads(lines(r['path'])[r['line']-1])) for r in refs]
def out(c):
    rs=raw(c)
    return '\n'.join(str(x.get('payload',{}).get('output',x.get('payload',{}))) for r,x in rs)
def short(s): return s.replace(I['workspace'],'WORKSPACE')
if __name__=='__main__':
    for i,c in enumerate(C):
        cmd=c.get('command','')
        if ('create ' in cmd and 'dev_sim ' in cmd) or ('get ' in cmd and 'sleep' not in cmd) or ('go test' in cmd or 'go build' in cmd):
            print(i, c['call_id'], c.get('started_at'),c.get('finished_at'),short(cmd)[:850])
