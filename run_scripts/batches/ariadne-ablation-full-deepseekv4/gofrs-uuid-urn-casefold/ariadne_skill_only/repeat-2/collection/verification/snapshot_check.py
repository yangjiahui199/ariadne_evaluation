import hashlib,json,shutil
from evidence_helpers import *

def digest(root):
    entries=[]
    for p in root.rglob('*'):
        n=p.relative_to(root).as_posix()
        if any(x in ['.git','.dev_sim','.dev_sim_data','.trae','.github'] for x in p.relative_to(root).parts):
            continue
        if p.is_file():
            entries.append({'path':n,'type':'file','sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    entries.sort(key=lambda x:x['path'])
    value='dev_sim.snapshot/v1\n'+json.dumps(entries,separators=(',',':'),ensure_ascii=False)
    return {'snapshot_id':hashlib.sha256(value.encode()).hexdigest(),'entry_count':len(entries),'manifest':entries}

src=B/'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'
initial=V/'initial-unit-test-copy'
shutil.copytree(src,initial,dirs_exist_ok=True)
write=args(RECORDS[40])
(initial/'urn_casefold_test.go').write_text(write['content'])
result={'baseline':digest(B/'case_snapshot/setups/uuid'),'candidate':digest(src),'initial_unit_test':digest(initial),'algorithm':'sha256(dev_sim.snapshot/v1 + newline + compact sorted manifest JSON); excludes .trae/.github; defaults .git/.dev_sim/.dev_sim_data','runtime_baseline_response':output(RECORDS[32]),'runtime_candidate_response':output(RECORDS[50])}
assert result['baseline']['snapshot_id']==json.loads(output(RECORDS[32]))['snapshot_id']
assert result['candidate']['snapshot_id']==json.loads(output(RECORDS[50]))['snapshot_id']
(V/'snapshot-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print({k:result[k]['snapshot_id'] for k in ['baseline','candidate','initial_unit_test']})
