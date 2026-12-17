import json,pathlib,re,collections
R=pathlib.Path('../..').resolve(); I=json.load(open('../collect-input.json')); T=json.load(open('../tool-events.json'))['records']; E=json.load(open('ariadne-execution.json'));cache={}
def raw(p,l):
 if p not in cache:cache[p]=(R/p).read_text().splitlines()
 return json.loads(cache[p][l-1])
def output(x):
 os=[]
 for o in x['observations']:
  z=raw(o['path'],o['line']);p=z.get('payload',{});s=p.get('output')
  if s is not None:os.append((o,str(s)))
 return os
def arg(x):
 a=[]
 for v in x['evidence'].get('submitted_at',[]):
  z=raw(v['path'],v['line']);a.append(z.get('payload',{}).get('arguments',''))
 return a
if __name__=='__main__':
 for n in range(len(T)):
  x=T[n]
  if n in [2131,213,259,260,261,262,263,264,265,266,267,268,269,270,300] or ('dev_sim' in x['command'] and re.search(r'\b(?:compile|deploy|test|ab|cd) create\b',x['command']) and not any(z in x['command'] for z in ['cat >','python3 -'])):
   print('\nCALL',n,x['command'][:600]);print('ARGS',str(arg(x))[:600]);print('TIMES',x['submitted_at'],x['started_at'],x['finished_at'],x['result_observed_at']);
   for o,s in output(x):print('OUTPUT',o,s[:1700])
 print('SESSION FILES',len(list((R/'evidences/trae/sessions').rglob('*.jsonl'))))
