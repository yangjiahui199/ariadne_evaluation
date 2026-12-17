import json,hashlib,re
from pathlib import Path
B=Path('../..').resolve();snap=B/'evidences/delivery-snapshots/click-parameter-spec-context-stress';base=B/'case_snapshot/setups/click'
rs=json.loads((B/'collection/tool-events.json').read_text())['records'];cache={};state={};mutations=[]
def raw(e):
 if e['path'] not in cache:cache[e['path']]=(B/e['path']).read_text().splitlines()
 return json.loads(cache[e['path']][e['line']-1])
for j,r in enumerate(rs):
 if r['name'] not in ['Edit','Write']:continue
 a=json.loads(raw(r['evidence']['submitted_at'][0])['payload']['arguments']);path=a.get('file_path','');rel=path.split('/workspace/')[-1]
 if not (base/rel).is_file():continue
 output='\n'.join(raw(e)['payload'].get('output','') for e in r['evidence'].get('result_observed_at',[]))
 success=output.startswith('Successfully ')
 mutations.append({'record':j,'path':rel,'success':success,'result_evidence':r['evidence'].get('result_observed_at',[])})
 if not success:continue
 current=state.get(rel,(base/rel).read_text())
 if r['name']=='Write':current=a['content']
 else:
  old=a['old_string'];new=a['new_string'];assert old in current,(j,rel,'old text missing')
  current=current.replace(old,new) if a.get('replace_all') else current.replace(old,new,1)
 state[rel]=current
changed=[];missing=[];unexpected=[];same=0
for p in base.rglob('*'):
 if not p.is_file():continue
 rel=str(p.relative_to(base));q=snap/rel
 if not q.exists():missing.append(rel);continue
 if p.read_bytes()!=q.read_bytes():changed.append(rel)
 else:same+=1
for rel,content in state.items():assert content.encode()==(snap/rel).read_bytes(),('runtime edits disagree with delivery',rel)
for rel in changed:
 if rel not in state:unexpected.append(rel)
manifest=json.loads((B/'case_snapshot/setups/context-replay/manifest.json').read_text());ctx=[]
for c in manifest['chunks']:
 p=B/'case_snapshot/setups/context-replay'/c['path'];q=snap/'context-replay'/c['path'];assert p.read_bytes()==q.read_bytes();ctx.append(c['chunk_id'])
result={'baseline':'case_snapshot/setups/click','delivery_snapshot':str(snap.relative_to(B)),'unchanged_baseline_files':same,'changed_files':sorted(changed),'missing_files':missing,'unexplained_changes':unexpected,'runtime_reconstruction_matches':sorted(state),'mutations':mutations,'unchanged_context_chunks':len(ctx),'candidate_source_snapshot':'573c2c70af2acd176090562fc1fd69aefab17f8cb6762fd5ccdfc7889406bcf4','identity_basis':'从正式基线重放本次实际成功 Edit/Write，逐字节匹配交付归档；原始 snapshot 响应为该源码关联生产标识，未使用归档树指纹代替它。'}
Path('snapshot-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ['mutations']},ensure_ascii=False,indent=2))
