from collect_helpers import *

if __name__=='__main__':
    baseline=B/'case_snapshot/setups/color'
    state={str(f.relative_to(baseline)):f.read_bytes() for f in baseline.rglob('*') if f.is_file()}
    snapshots={};bindings={};errors=[];observed={};edits=[]
    def identity():
        hashes={k:hashlib.sha256(v).hexdigest() for k,v in state.items()}
        canonical=json.dumps(hashes,sort_keys=True,separators=(',',':')).encode()
        sid='collector-sha256:'+hashlib.sha256(canonical).hexdigest()
        snapshots[sid]=hashes
        return sid
    actions=sorted(enumerate(R),key=lambda x:dt(x[1]['submitted_at']))
    for i,r in actions:
        bindings[r['call_id']]=identity()
        if r['name']=='Edit':
            a=args(i);p=pathlib.Path(a['file_path']);rel=str(p.relative_to(B/'workspace')) if p.is_relative_to(B/'workspace') else None
            if rel and output(i).startswith('Successfully edited'):
                old=state[rel].decode();count=old.count(a['old_string'])
                if count!=1 and not a.get('replace_all'):errors.append({'index':i,'path':rel,'matching_segments':count});continue
                state[rel]=old.replace(a['old_string'],a['new_string'], -1 if a.get('replace_all') else 1).encode()
                edits.append({'index':i,'call_id':r['call_id'],'path':rel,'result_observed_at':r['result_observed_at'],'source_snapshot_after':identity(),'evidence':refs(i)})
    expected=json.loads((V/'source-manifests.json').read_text())
    for name,m in expected['deliveries'].items():
        cutoff=m['snapshot_at']; applicable=[e for e in edits if dt(e['result_observed_at'])<=dt(cutoff)]
        sid=applicable[-1]['source_snapshot_after'] if applicable else list(snapshots)[0]
        observed[name]={'reconstructed_source_snapshot':sid,'archive_source_snapshot':m['source_snapshot'],'all_files_match':snapshots[sid]==m['files'],'last_edit_call_id':applicable[-1]['call_id'] if applicable else None}
    write('runtime-candidate-bindings.json',{'algorithm':'Replay only original successful Edit responses from immutable case baseline; failed attempts do not modify state. No instruction is executed. Temporary test files removed within Bash are excluded from evaluated source identity.','errors':errors,'bindings':bindings,'manifests':snapshots,'edits':edits,'deliveries':observed})
    print('errors',errors,'delivery matches',{k:v['all_files_match'] for k,v in observed.items()})
