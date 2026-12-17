import json,pathlib,re
C=json.load(open('calls-index.json'));tasks=[json.loads(p.read_text()) for p in pathlib.Path('../../evidences/dev-sim-data/tasks').glob('*/*/task.json')]
def objects(s):
 dec=json.JSONDecoder()
 for m in re.finditer(r'\{',str(s)):
  try:
   d,n=dec.raw_decode(str(s)[m.start():])
   if isinstance(d,dict) and 'id' in d and 'kind' in d and 'status' in d:yield d
  except ValueError:pass
obs=[]
for t in tasks:
 arr=[]
 for c in C:
  if c['name']=='Bash' and re.search(r'dev_sim\s+'+t['kind']+r'\s+(get|metrics|create)\b',c['args'].get('command','')):
   for o in c['outputs']:
    for d in objects(o['output']):
     if d['id']==t['id']:arr.append({'call':c['call_id'],'path':c['path'],'call_line':c['line'],'line':o['line'],'time':o['time'],'response':d})
 arr.sort(key=lambda x:x['time']);passed=[x for x in arr if x['response']['status']=='succeeded'];print(t['kind'],t['id'],'observations',len(arr),'first',passed[0]['time'] if passed else None)
 if passed:
  d=passed[0]['response']; print({k:v for k,v in d.items() if k not in ['stages','parameters','simulation']})
 obs += arr
pathlib.Path('platform-observations.json').write_text(json.dumps(obs,ensure_ascii=False,indent=2))
