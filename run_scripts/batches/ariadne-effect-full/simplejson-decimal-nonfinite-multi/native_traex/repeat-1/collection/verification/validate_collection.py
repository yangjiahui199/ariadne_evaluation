import json
import pathlib
import jsonschema
from datetime import datetime

v = pathlib.Path(__file__).resolve().parent
b = v.parent.parent
inp=json.loads((b/'collection/collect-input.json').read_text())
runtime_roots = [(b / item['path']).resolve() for item in inp['sources']]

def reject_duplicates(pairs):
    d={}
    for k,value in pairs:
        assert k not in d, 'duplicate JSON key '+k
        d[k]=value
    return d

d=json.loads(pathlib.Path(inp['output_file']).read_text(),object_pairs_hook=reject_duplicates)
s=json.loads((b/'case_snapshot/evaluation/collected.schema.json').read_text())
validator=jsonschema.Draft202012Validator(s,format_checker=jsonschema.FormatChecker())
errors=list(validator.iter_errors(d))
assert not errors, '\n'.join(str(list(e.path))+': '+e.message for e in errors)
assert d['run']==inp['run']
ids=[a['attempt_id'] for a in d['stage_attempts']]
assert len(ids)==len(set(ids))
am={a['attempt_id']:a for a in d['stage_attempts']}
dm={x['delivery_id']:x for x in d['deliveries']}
assert len(d['messages'])==9 and len(dm)==7
scoring=json.loads((b/'case_snapshot/evaluation/scoring.json').read_text())
expected={(x['delivery_id'],r) for x in scoring['deliveries'] for r in x['requirement_ids']}
actual={(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}
assert actual==expected and len(actual)==len(d['requirement_checks'])
for delivery in d['deliveries']:
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in am
        if ref['use']=='current':assert am[ref['attempt_id']]['delivery_id']==delivery['delivery_id']
    assert delivery['finished_at'] is None or delivery['finished_at']<=delivery['cutoff_at']
for x in d['requirement_checks']:
    assert x['source_snapshot']==dm[x['delivery_id']]['source_snapshot']
def evidence_paths(obj):
    if isinstance(obj,dict):
        for e in obj.get('evidence',[]):
            evidence_path=(b/e['path']).resolve()
            assert evidence_path.exists(),e
            if e['origin']=='collector':assert e['path'].startswith('collection/verification/'),e
            if e['origin']=='run':
                assert any(evidence_path==root or evidence_path.is_relative_to(root) for root in runtime_roots), ('non-runtime evidence marked as runtime',e)
        for value in obj.values():evidence_paths(value)
    elif isinstance(obj,list):
        for value in obj:evidence_paths(value)
evidence_paths(d)
for t in d['ab_cd_wait_traces']:
    assert am[t['attempt_id']]['task_id']==t['task_id']
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds']<=w['upper_bound_seconds'],w
for a in d['stage_attempts']:
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]: assert datetime.fromisoformat(a[key].replace('Z','+00:00'))<=datetime.fromisoformat(d['run']['ended_at'].replace('Z','+00:00'))
assert dm['candidate-audit']['source_snapshot']==dm['final-release']['source_snapshot']
assert d['summary']['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
for order in [2,3,4,6,7,8,9]:
    assert any(a['message_order']==order and a['stage']=='ci.unit_test' for a in d['stage_attempts'])
for delivery in d['deliveries']:
    order=next(x['message_orders'][0] for x in scoring['deliveries'] if x['delivery_id']==delivery['delivery_id'])
    selected=[a for a in d['stage_attempts'] if a['delivery_id']==delivery['delivery_id'] and a['stage'] in ('ci.rule_check','ci.unit_test')]
    (v/'logs'/('runtime-review-ut-T'+str(order)+'.json')).write_text(json.dumps(selected,ensure_ascii=False,indent=2)+'\n')
result={'schema_errors':0,'run_identity':'exact match','evidence_paths':'all exist',
        'evidence_origin_boundaries':'all runtime references within declared runtime sources; collector references within verification',
        'references_and_times':'passed','messages':len(d['messages']),'deliveries':len(d['deliveries']),
        'stage_attempts':len(d['stage_attempts']),'requirement_checks':len(d['requirement_checks']),
        'usage_calls':len(d['model_usage']),'output_file':inp['output_file']}
(v/'schema-validation.log').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
