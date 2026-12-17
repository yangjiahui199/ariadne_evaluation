import copy
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parents[1]
inp=json.loads((BASE/'collection/collect-input.json').read_text())
arch=json.loads((BASE/'evidences/collect-input.json').read_text())
for key in ['run','sources','delivery_snapshots']:
    assert inp[key]==arch[key],key
path=Path(inp['output_file'])
before=json.loads(path.read_text())
out=copy.deepcopy(before)
changed=[]
def repair(value,location='$'):
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=set(value) and value['path']=='collection/collect-input.json':
            assert value['origin']=='run'
            value['path']='evidences/collect-input.json'
            changed.append(location)
        for key,child in value.items():repair(child,location+'.'+key)
    elif isinstance(value,list):
        for n,child in enumerate(value):repair(child,location+'['+str(n)+']')
repair(out)
assert changed,'No references matched; check current candidate before running repair again'
comparison=copy.deepcopy(out)
def undo(value):
    if isinstance(value,dict):
        if {'path','locator','origin','note'}<=set(value) and value['path']=='evidences/collect-input.json':
            value['path']='collection/collect-input.json'
        for child in value.values():undo(child)
    elif isinstance(value,list):
        for child in value:undo(child)
undo(comparison)
assert comparison==before,'Unexpected changes beyond evidence paths'
path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
record=dict(origin='collector',diagnostic='collection/validation-error.json',
    reason='Runtime evidence references pointed to the collector entry instead of the original runner archive.',
    old_path='collection/collect-input.json',new_path='evidences/collect-input.json',
    verified_equal_fields=['run','sources','delivery_snapshots'],corrected_locations=changed,
    all_other_candidate_fields_unchanged=True)
(ROOT/'provenance-correction.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
print('Corrected runtime evidence references:',len(changed))
print('All referenced archive fields match; all other candidate fields unchanged.')
