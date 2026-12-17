import json,sys
from pathlib import Path

FRAMEWORK=Path('/data00/dev_sim_benchmark')
sys.path.insert(0,str(FRAMEWORK))
from run_scripts.collector.ariadne_execution import build_execution,VERSION,load_execution

V=Path.cwd().resolve();R=V.parent.parent;inp=json.load(open(V.parent/'collect-input.json'));main=Path(inp['ariadne_execution_file']);current=json.load(open(main))
detail=V/'ariadne-execution-detail.json'
if current.get('schema_version')=='collector.ariadne-execution.v1':
    detail.write_text(json.dumps(current,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
raw_manifest=json.load(open(R/'evidences/collect-input.json'))
outer=build_execution(raw_manifest,R)
assert outer is not None and outer['version']==VERSION and outer['run_id']==inp['run']['run_id']
main.write_text(json.dumps(outer,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
p=Path(inp['output_file']);candidate=json.load(open(p));changes=[]
def repair_refs(obj):
    if isinstance(obj,dict):
        if obj.get('path')=='collection/verification/ariadne-execution.json' and obj.get('origin')=='collector':
            before=dict(obj)
            obj['locator']='$.routes, $.nodes, $.invalidations, $.background_actions, $.root_coverage, $.business_actions_complete'
            obj['note']='公共解析器依据本次原始归档生成的标准外部执行序列；包含实际路由决策、18次节点执行、失效和后台动作，外层状态不代替业务结果。'
            changes.append({'before':before,'after':dict(obj)})
        for val in obj.values():repair_refs(val)
    elif isinstance(obj,list):
        for val in obj:repair_refs(val)
repair_refs(candidate)
for delivery in candidate['deliveries']:
    delivery['evidence'].append({'path':'collection/verification/ariadne-execution-detail.json','locator':'$.events, $.attempts, $.steps, $.batches, $.routing_calls, $.time_conflicts','origin':'collector','note':'独立保存的补充逐事件归档及外层时间冲突；每项保留原始文件和定位，不覆盖标准外部执行文件。'})
candidate['limitations']=[s.replace('collection/verification/ariadne-execution.json $.time_conflicts','collection/verification/ariadne-execution-detail.json $.time_conflicts') for s in candidate['limitations']]
p.write_text(json.dumps(candidate,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
assert load_execution(candidate,R,verify_raw=True)==outer
(V/'outer-repair-audit.json').write_text(json.dumps({'method':'Regenerate the standard outer trace using the public read-only parser and the original run manifest; preserve supplemental event detail separately.','version':VERSION,'run_id':outer['run_id'],'session_id':outer['session_id'],'routes':len(outer['routes']),'nodes':len(outer['nodes']),'root_coverage':outer['root_coverage'],'business_actions_complete':outer['business_actions_complete'],'changes':changes,'raw_archive_equality_verified':True},ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'version':outer['version'],'run_id':outer['run_id'],'session_id':outer['session_id'],'routes':len(outer['routes']),'nodes':len(outer['nodes']),'root_coverage':outer['root_coverage'],'business_actions_complete':outer['business_actions_complete'],'raw_archive_equality_verified':True},ensure_ascii=False,indent=2))
