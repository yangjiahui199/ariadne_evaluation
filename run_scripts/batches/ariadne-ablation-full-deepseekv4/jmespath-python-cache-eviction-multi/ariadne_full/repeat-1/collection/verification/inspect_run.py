import json,pathlib,re,collections
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();I=json.loads((B/'collection/collect-input.json').read_text());X=json.loads((V/'ariadne-execution.json').read_text());T=json.loads((B/'collection/tool-events.json').read_text())['records'];cache={}
def line(p,n):
 if p not in cache:cache[p]=(B/p).read_text().splitlines()
 return json.loads(cache[p][n-1])
def payload(r,which):
 es=r['evidence'].get(which,[])
 return [line(e['path'],e['line']) for e in es]
def args(r):
 for x in payload(r,'submitted_at'):
  p=x['payload']
  if p.get('type')=='function_call':
   try:return json.loads(p.get('arguments','{}'))
   except:return {}
 return {}
def output(r):
 return '\n'.join(x['payload'].get('output','') for x in payload(r,'result_observed_at') if x['payload'].get('type')=='function_call_output')
def compact(r):return {**r,'args':args(r),'output':output(r)}
E=[compact(r) for r in T];(V/'enriched-events.json').write_text(json.dumps(E,ensure_ascii=False))
# Keep navigation out of final evidences. Origin of all facts is original referenced rows.
lines=[]
for ni,n in enumerate(X['nodes']):
 lines.append(f'NODE {ni} T{n["message_order"]} {n["node_ref"]}')
 sids=[a['session_id'] for a in n['attempts']]
 for r in E:
  if r['session_id'] not in sids:continue
  if r['name'] in ['Write','Edit']:lines.append(f'{r["call_id"]} {r["submitted_at"]} {r["name"]} {r["args"].get("file_path",r["args"].get("path"))}')
  elif r['name']=='Bash' and (re.search(r'\bunittest\b|\bcompileall\b|\bgit diff\b|\bdev_sim\b|\bsleep\b|\btime.sleep\b',r['command'])):lines.append(f'{r["call_id"]} {r["submitted_at"]} exit={r["exit_code"]} command={r["command"][:650]!r} output={r["output"][-300:]!r}')
(V/'navigation.txt').write_text('\n'.join(lines))
print('Saved enriched navigation',len(E),'records',len(lines),'lines')
