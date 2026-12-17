import json, copy, hashlib
from pathlib import Path

V=Path(__file__).resolve().parent;R=V.parent.parent
input_path=R/'collection/collect-input.json'
inp=json.loads(input_path.read_text());out=Path(inp['output_file'])
before=json.loads(out.read_text());fixed=copy.deepcopy(before)
metadata={'source_path':'collection/collect-input.json','origin':'collector','note':'收集者从调用方入口提取的运行器元数据，不属于被测运行原有证据。','run':inp['run'],'delivery_snapshots':inp['delivery_snapshots']}
(V/'runner_input_metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
changes=[]
def walk(x,loc='$'):
    if isinstance(x,dict):
        if {'path','locator','origin','note'}<=x.keys() and x['path']=='collection/collect-input.json':
            original=copy.deepcopy(x)
            x['path']='collection/verification/runner_input_metadata.json'
            x['origin']='collector'
            x['note']='收集者从调用方 collection/collect-input.json 提取的运行器快照定位与确认时间；不是被测运行原有证据。archive 指纹不作源码 ID。'
            changes.append({'location':loc,'before':original,'after':copy.deepcopy(x)})
        else:
            for key,value in x.items():walk(value,loc+'.'+key)
    elif isinstance(x,list):
        for n,value in enumerate(x):walk(value,loc+'['+str(n)+']')
walk(fixed)
assert len(changes)==7, f'unexpected change count: {len(changes)}'
for key in before:
    if key!='deliveries':assert before[key]==fixed[key], key
for a,b in zip(before['deliveries'],fixed['deliveries']):
    assert {k:v for k,v in a.items() if k!='evidence'}=={k:v for k,v in b.items() if k!='evidence'}
    for ea,eb in zip(a['evidence'],b['evidence']):
        if ea['path']!='collection/collect-input.json':assert ea==eb
out.write_text(json.dumps(fixed,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
(V/'evidence-origin-repair.log').write_text('Diagnostic: '+(R/'collection/validation-error.json').read_text()+'\n'+json.dumps(changes,ensure_ascii=False,indent=2)+'\nOnly seven evidence path/origin/note records were changed; all other candidate fields remain identical.\n')
print('Repaired evidence references:',len(changes))
print('Output:',out)
