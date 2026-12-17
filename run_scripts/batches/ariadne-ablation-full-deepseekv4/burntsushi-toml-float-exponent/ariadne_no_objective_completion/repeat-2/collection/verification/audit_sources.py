from inspect_evidence import *
import hashlib,difflib
A=B/'evidences/delivery-snapshots/burntsushi-toml-float-exponent';U=B/'case_snapshot/setups/toml'
texts={'encode.go':(U/'encode.go').read_text(),'encode_float_exponent_test.go':None};actions=[]
for i,x in enumerate(C):
 if x['name'] not in ['Edit','Write']:continue
 try:a=json.loads(call(i)['arguments'])
 except Exception:continue
 basename=pathlib.Path(a.get('file_path','')).name
 if basename not in texts:continue
 o=output(i);ok=o.startswith('Successfully')
 actions.append({'record_index':i,'call_id':x['call_id'],'name':x['name'],'file':basename,'succeeded':ok,'raw_call':x['evidence']['submitted_at'][0],'raw_response':x['evidence']['result_observed_at'][0],'output':o})
 if not ok:continue
 if x['name']=='Write':texts[basename]=a['content']
 else:
  assert a['old_string'] in texts[basename],(i,'missing old')
  texts[basename]=texts[basename].replace(a['old_string'],a['new_string']) if a.get('replace_all') else texts[basename].replace(a['old_string'],a['new_string'],1)
assert all(texts[k]==(A/k).read_text() for k in texts)
base_manifest=json.loads((B/'evidences/dev-flow/worktree/baseline_raw.json').read_text())['manifest'];bhash={m['path']:m['sha256'] for m in base_manifest if m['type']=='file'}
audit=json.loads(pathlib.Path('snapshot-audit.json').read_text());tracked=list(bhash);diffs=[k for k in tracked if k in audit['hashes'] and audit['hashes'][k]!=bhash[k]];missing=[k for k in tracked if k not in audit['hashes']];print('RAW RECONSTRUCTED',len(actions),'failed edits',sum(not a['succeeded'] for a in actions),'baseline diffs',diffs,'missing',missing)
result={'raw_edit_reconstruction_matches_delivery':True,'files':[{'path':k,'sha256':hashlib.sha256(texts[k].encode()).hexdigest()} for k in texts],'actions':actions,'baseline_manifest_changed':diffs,'baseline_manifest_missing':missing,'baseline_manifest_reference':{'path':'evidences/dev-flow/worktree/baseline_raw.json','locator':'$.manifest'},'runtime_snapshot_confirmations':[]}
for i in [143,188,260,316,604]:
 j=[o for o in objects(output(i)) if isinstance(o,dict) and o.get('snapshot_id')==audit['source_snapshot']];assert j,(i,'snapshot absent')
 result['runtime_snapshot_confirmations'].append({'record_index':i,'snapshot_id':j[0]['snapshot_id'],'raw_response':C[i]['evidence']['result_observed_at'][0]})
pathlib.Path('source-binding-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
