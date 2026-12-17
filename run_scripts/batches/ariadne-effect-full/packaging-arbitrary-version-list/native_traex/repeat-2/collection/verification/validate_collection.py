from datetime import datetime
import json
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
inp = json.loads((RUN/'collection/collect-input.json').read_text())
runtime_sources = [(RUN/source['path']).resolve() for source in inp['sources']]

def no_duplicates(pairs):
    d = {}
    for k,v in pairs:
        if k in d:
            raise ValueError('duplicate key '+k)
        d[k]=v
    return d

def parse(path):
    return json.loads(path.read_text(), object_pairs_hook=no_duplicates,
                      parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))

data = parse(Path(inp['output_file']))
schema = parse(RUN/'case_snapshot/evaluation/collected.schema.json')
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
attempts = {a['attempt_id']:a for a in data['stage_attempts']}
assert len(attempts)==len(data['stage_attempts'])
assert len({a['task_id'] for a in attempts.values() if a['task_id']})==sum(a['task_id'] is not None for a in attempts.values())
assert len({(u['session_id'],u['call_id']) for u in data['model_usage']})==len(data['model_usage'])
criteria = parse(RUN/'case_snapshot/evaluation/scoring.json')
assert {d['delivery_id'] for d in data['deliveries']}=={d['delivery_id'] for d in criteria['deliveries']}

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00'))

for delivery in data['deliveries']:
    assert dt(delivery['cutoff_at'])<=dt(data['run']['ended_at'])
    assert dt(delivery['snapshot_at'])<=dt(delivery['cutoff_at'])
    assert dt(delivery['finished_at'])<=dt(delivery['cutoff_at'])
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        assert attempts[ref['attempt_id']]['delivery_id']==delivery['delivery_id']
        assert ref['use']=='current' and ref['reused_at'] is None
    expected = next(d['requirement_ids'] for d in criteria['deliveries'] if d['delivery_id']==delivery['delivery_id'])
    got = [c['requirement_id'] for c in data['requirement_checks'] if c['delivery_id']==delivery['delivery_id']]
    assert sorted(expected)==sorted(got)
for a in attempts.values():
    times = [a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k] is not None]
    assert all(dt(data['run']['started_at'])<=dt(t)<=dt(data['run']['ended_at']) for t in times)
    assert all(dt(x)<=dt(y) for x,y in zip(times,times[1:]))
    for ident in a['parameters'].get('local_validation_attempt_ids',[]):
        assert ident in attempts
for trace in data['ab_cd_wait_traces']:
    a=attempts[trace['attempt_id']]
    assert (a['task_id'],a['stage'])==(trace['task_id'],trace['stage'])
    assert len({w['wait_id'] for w in trace['waits']})==len(trace['waits'])
    for wait in trace['waits']:
        assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']

evidence_count=0
def inspect(value):
    global evidence_count
    if isinstance(value,list):
        for item in value: inspect(item)
    elif isinstance(value,dict):
        if {'path','locator','origin','note'}<=value.keys():
            p=Path(value['path'])
            assert not p.is_absolute(),value
            p=RUN/p
            assert p.exists(),value
            if value['origin']=='run':
                resolved = p.resolve()
                assert any(resolved == source or
                           (source.is_dir() and resolved.is_relative_to(source))
                           for source in runtime_sources),value
            if value['origin']=='collector':
                assert p.is_relative_to(HERE),value
            evidence_count+=1
        for item in value.values(): inspect(item)
inspect(data)
log = dict(schema_valid=True, unique_ids_and_references_valid=True,
           timestamps_within_run_and_ordered=True, evidence_paths_exist=True,
           evidence_origins_match_declared_sources=True,
           evidence_reference_count=evidence_count,
           stage_attempt_count=len(attempts), requirement_check_count=len(data['requirement_checks']),
           model_usage_count=len(data['model_usage']),
           summary=data['summary'],
           note='只校验结构、引用及时间事实，不计算评分或生成完成标志。')
(HERE/'collection-validation.log').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print('Schema and consistency validation passed; evidence references:',evidence_count)
print('wall_time_seconds',data['summary']['wall_time_seconds'])
print('platform_wait_seconds',data['summary']['platform_wait_seconds'])
print('total_tokens',data['summary']['total_tokens'])
