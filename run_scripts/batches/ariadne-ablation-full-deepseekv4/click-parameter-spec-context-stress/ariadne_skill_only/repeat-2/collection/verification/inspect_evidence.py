import json,pathlib,re,datetime
ROOT=pathlib.Path('../..').resolve()
INPUT=json.load(open('../collect-input.json'))
RECORDS=json.load(open('../tool-events.json'))['records']
CACHE={}
def lines(path):
 if path not in CACHE:CACHE[path]=[json.loads(x) for x in (ROOT/path).read_text().splitlines()]
 return CACHE[path]
def raw(ref):return lines(ref['path'])[ref['line']-1]
def call(i):return raw(RECORDS[i]['evidence']['submitted_at'][0])
def args(i):
 p=call(i)['payload']; a=p.get('arguments',{});return json.loads(a) if isinstance(a,str) else a
def out(i):return '\n'.join(str(raw(r)['payload'].get('output','')) for r in RECORDS[i]['evidence'].get('result_observed_at',[]))
def refs(i,k=None):
 d=RECORDS[i]['evidence'];r=d.get(k,[]) if k else [v for vs in d.values() for v in vs];return list({(x['path'],x['line']):x for x in r}.values())
if __name__=='__main__':
 for i in [95,96,97,98,100,101,102,103,104,105,106,115,129,146,147,148,149,150,151,152,153,155,156,158,162,164,174,175,177,185,186,194,195,239,240,387]:
  print('\nINDEX',i,RECORDS[i]['name'],'ARGS',str(args(i))[:220] if RECORDS[i]['name']!='Bash' else '');s=out(i)
  if i in [162,164,174,175,177,185,186,194,195,239,240,387]:
   decoder=json.JSONDecoder(); j=0
   while j<len(s):
    j=s.find('{',j)
    if j<0:break
    try:d,n=decoder.raw_decode(s[j:]);j+=n
    except: j+=1;continue
    if isinstance(d,dict):print({k:d.get(k) for k in ['id','kind','status','created_at','started_at','finished_at','parameters','result']})
  else:print(s[:3200] if i in [146,149,150,152] else s[:700])
