import json,hashlib,subprocess
from pathlib import Path
cs=json.load(open('calls-index.json'));inp=json.load(open('../collect-input.json'));base=Path('../../case_snapshot/setups/uuid');state={'util.go':(base/'util.go').read_text()};proof=[];report=[];last=0
for s in inp['delivery_snapshots']:
 for idx in range(last,len(cs)):
  c=cs[idx]
  if c['time']>s['snapshot_at']:last=idx;break
  args=c['args'];name=args.get('file_path','').rsplit('/',1)[-1] if isinstance(args,dict) else ''
  if c['name'] in ['Write','Edit'] and name in ['util.go','util_test.go']:
   assert 'Successfully' in c['result']['output']
   if c['name']=='Write':state[name]=args['content']
   else:
    assert state[name].count(args['old_string'])>=1
    state[name]=state[name].replace(args['old_string'],args['new_string'],-1 if args.get('replace_all') else 1)
   proof.append({'path':c['path'],'locator':f"lines {c['line']}, {c['result']['line']}; call_id={c['call_id']}",'origin':'run','note':f'实际成功 {c["name"]} {name} 内容'})
  if c['name']=='Bash' and 'gofmt -w util_test.go' in args.get('command',''):
   # Reproduce only the known formatting transformation, never execute raw log commands.
   q=subprocess.run(['gofmt'],input=state['util_test.go'],text=True,capture_output=True,check=True);state['util_test.go']=q.stdout
   proof.append({'path':c['path'],'locator':f"lines {c['line']}, {c['result']['line']}",'origin':'run','note':'运行实际 gofmt -w 格式化；收集副本仅重现同一确定性格式转换'})
 else:last=len(cs)
 root=Path('../..')/s['path'];matches={name:(root/name).read_text()==content for name,content in state.items()}
 report.append({'delivery_id':s['delivery_id'],'files_match_recorded_mutations':matches,'all_modified_source_files_match':all(matches.values()),'source_mutation_evidence':list(proof),'unchanged_files_evidence':'collection/verification/snapshot-verification.json changed_from_case_baseline only util.go and util_test.go'})
 print(s['delivery_id'],matches)
Path('source-reconstruction-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
