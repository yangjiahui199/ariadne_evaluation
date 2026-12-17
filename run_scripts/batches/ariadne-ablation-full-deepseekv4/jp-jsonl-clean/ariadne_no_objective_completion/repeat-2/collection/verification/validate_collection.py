import json, pathlib, re, datetime, collections, hashlib
from inspect_evidence import ROOT,V,INPUT,TOOLS
from jsonschema import Draft202012Validator, FormatChecker

p=pathlib.Path(INPUT['output_file'])
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate JSON key '+k)
        d[k]=v
    return d
x=json.loads(p.read_text(),object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
schema=json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
Draft202012Validator.check_schema(schema)
errors=[str(e) for e in Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(x)]
assert not errors,errors
attempts={a['attempt_id']:a for a in x['stage_attempts']};assert len(attempts)==len(x['stage_attempts'])
tasks=[a['task_id'] for a in attempts.values() if a['task_id']];assert len(tasks)==len(set(tasks))
declared=json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in declared}=={d['delivery_id'] for d in x['deliveries']}
for d in x['deliveries']:
    for ref in d['stage_refs']:assert ref['attempt_id'] in attempts
    assert d['source_snapshot'] is not None and d['cutoff_at']==INPUT['run']['ended_at']
    declaration=next(v for v in declared if v['delivery_id']==d['delivery_id'])
    actual=[r['requirement_id'] for r in x['requirement_checks'] if r['delivery_id']==d['delivery_id']]
    assert sorted(actual)==sorted(declaration['requirement_ids'])
    assert all(r['source_snapshot']==d['source_snapshot'] for r in x['requirement_checks'] if r['delivery_id']==d['delivery_id'])
for w in x['ab_cd_wait_traces']:
    assert w['attempt_id'] in attempts and attempts[w['attempt_id']]['task_id']==w['task_id']
    for wait in w['waits']:assert wait['started_at'] is None and wait['finished_at'] is None
    assert len(w['waits'])==len(set(z['wait_id'] for z in w['waits']))
usage_keys=[(u['session_id'],u['call_id']) for u in x['model_usage']];assert len(usage_keys)==len(set(usage_keys))
assert len(x['summary']['message_response_seconds'])==len(x['messages'])
assert len(x['summary']['delivery_elapsed_seconds'])==len(x['deliveries'])
assert len(x['summary']['stage_attempt_elapsed_seconds'])==len(x['stage_attempts'])
assert x['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in x['model_usage'])
assert x['run']==INPUT['run']

all_evidence=[]
def walk(v,path='$'):
    if isinstance(v,dict):
        if set(['path','locator','origin','note'])<=set(v):all_evidence.append((path,v))
        for k,a in v.items():walk(a,path+'.'+k)
    elif isinstance(v,list):
        for i,a in enumerate(v):walk(a,path+'['+str(i)+']')
walk(x)
pathcache={};jsoncache={};ev_errors=[]
for at,e in all_evidence:
    file=(ROOT/e['path'] if not pathlib.Path(e['path']).is_absolute() else pathlib.Path(e['path'])).resolve()
    assert file.is_relative_to(ROOT.resolve()),(at,'evidence outside this run',str(file))
    if not file.is_file():ev_errors.append([at,'missing file',e]);continue
    if e['locator'] is None:ev_errors.append([at,'missing locator',e]);continue
    if e['origin']=='collector':
        assert file.is_relative_to(V.resolve()) and file!=p.resolve(),(at,'independent evidence outside verification',str(file))
    else:
        assert not file.is_relative_to((ROOT/'collection').resolve()) and not file.is_relative_to((ROOT/'.runtime').resolve()),(at,'non-runtime evidence marked as runtime',str(file))
    if file not in pathcache:
        text=file.read_text();pathcache[file]=(text,text.splitlines())
    text,lines=pathcache[file];loc=e['locator']
    for m in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',loc):
        a=int(m.group(1));b=int(m.group(2) or m.group(1))
        if not 1<=a<=b<=len(lines):ev_errors.append([at,'invalid lines',e,len(lines)])
    if loc.startswith('$'):
        if file not in jsoncache:jsoncache[file]=json.loads(text)
        for expr in loc.split(';'):
            expr=expr.strip()
            if not expr.startswith('$'):continue
            obj=jsoncache[file]
            try:
                for part in re.findall(r'\.([\w]+)|\[(\d+)\]',expr[1:]):
                    obj=obj[part[0]] if part[0] else obj[int(part[1])]
            except (KeyError,IndexError,TypeError) as ex:ev_errors.append([at,'invalid JSON field',expr,str(ex)])
assert not ev_errors,ev_errors
tool_lookup={(t['session_id'],t['turn_id'],t['call_id']):t for t in TOOLS}
tool_ref_count=0
def check_tool_refs(value):
    global tool_ref_count
    if isinstance(value,dict):
        if {'session_id','turn_id','call_id','scope'}<=value.keys():
            assert (value['session_id'],value['turn_id'],value['call_id']) in tool_lookup
            assert value['scope'] in ['stage_command','command_container','action_sequence']
            tool_ref_count+=1
        for child in value.values():check_tool_refs(child)
    elif isinstance(value,list):
        for child in value:check_tool_refs(child)
check_tool_refs(x)
for a in attempts.values():
    for aid in a['parameters'].get('local_attempt_ids',[]):assert aid in attempts
provenance=json.loads((V/'runner-input-evidence.json').read_text())
assert provenance['copied_fields']==INPUT
assert provenance['source_sha256']==hashlib.sha256((ROOT/provenance['source_path']).read_bytes()).hexdigest()
baseline=json.loads((V/'repair-baseline.json').read_text())
for name,digest in baseline['original_input_sha256'].items():
    assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==digest,(name,'original evidence changed')
report=dict(schema_valid=True,reference_validation_passed=True,evidence_locator_validation_passed=True,evidence_origin_validation_passed=True,original_inputs_unchanged=True,runner_input_copy_verified=True,tool_reference_count=tool_ref_count,evidence_reference_count=len(all_evidence),unique_evidence_locations=len(set((e['path'],e['locator']) for at,e in all_evidence)),message_count=len(x['messages']),delivery_count=len(x['deliveries']),requirement_check_count=len(x['requirement_checks']),stage_attempt_count=len(x['stage_attempts']),platform_task_count=len(tasks),model_call_count=len(x['model_usage']),completion_coverage=x['completion_interceptions']['coverage'],stage_status_counts=dict(collections.Counter(a['status'] for a in attempts.values())),required_stages_observed=sorted(set(a['stage'] for a in attempts.values()) & set(declared[0]['required_stages'])),requirement_statuses={r['requirement_id']:r['status'] for r in x['requirement_checks']},summary=x['summary'])
(V/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='summary'},ensure_ascii=False,indent=2))
