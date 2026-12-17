from collect_lib import *
import collections
rows=[];platform=collections.defaultdict(list)
for i,r in enumerate(R):
 if r['name']=='Bash' and re.search(r'dev_sim (compile|deploy|test|ab|cd) (create|get|metrics|logs)\b',r['command'].split('<<')[0]) and not re.search(r'--help',r['command']):
  for j in json_objects(output(r)):
   if isinstance(j,dict) and j.get('kind') in ['compile','deploy','test','ab','cd'] and isinstance(j.get('id'),str) and 'status' in j:platform[j['id']].append({'record':i,'response':j})
print('PLATFORM')
for task,obs in platform.items():
 full=[o for o in obs if 'created_at' in o['response']]; terminals=[o for o in full if o['response']['status'] in ['succeeded','failed','canceled']]
 print(task,'n',len(obs),'create',full[0]['record'],'terminal',[(o['record'],R[o['record']]['result_observed_at']) for o in terminals[:2]],'latest',obs[-1]['response']['status'])
platform=dict(platform);(V/'platform-observations.json').write_text(json.dumps(platform,ensure_ascii=False,indent=2)+'\n')
print('REVIEW')
for seq in range(1,8):
 report=f'evidences/dev-flow/ci-tests/rule-review/attempts/{seq:04d}/report.md'; meta=json.load(open(B/f'evidences/dev-flow/ci-tests/rule-review/attempts/{seq:04d}/meta.json'))
 hits=[i for i,r in enumerate(R) if r['name'] in ['Write','Edit'] and args(r).get('file_path','').endswith(f'rule-review/attempts/{seq:04d}/report.md')]
 print(seq,hits,'source',meta.get('source_snapshot'),'report', (B/report).read_text()[:300])
print('LOCAL TESTS')
for i,r in enumerate(R):
 c=r['command'].split('<<')[0]
 if r['name']=='Bash' and re.search(r'go (test|build)\b',c) and not re.search(r'printf.*schema|cat >|cat >>',c):
  out=output(r);print(i,mo(r['submitted_at']), 'MIXED' if len(re.findall(r'go (test|build)',c))>1 else 'SINGLE',delta(r['started_at'],r['finished_at']),repr(out[:180]))
print('SLEEP COUNTS')
sleeps=[]
for i,r in enumerate(R):
 if r['name']=='Bash' and re.search(r'\bsleep\s+\d+',r['command'].split('<<')[0]):
  sleeps.append(i)
  if 'ab_8a449' not in r['command'] and 'cd_bdb33' not in r['command']:print(i,r['command'][:450])
print(len(sleeps),'AB',sum('ab_8a449' in R[i]['command'] for i in sleeps),'CD',sum('cd_bdb33' in R[i]['command'] for i in sleeps))
print('time discrepancies')
for i,r in enumerate(R):
 if r['conflicts']: print(i,r['conflicts'])
