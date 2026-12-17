import pathlib,json,datetime,collections,ast,re
import jsonschema

HERE=pathlib.Path(__file__).resolve().parent
RUN=HERE.parent.parent
INPUT=json.loads((RUN/'collection/collect-input.json').read_text())

def unique_object(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate JSON key '+k)
        out[k]=v
    return out
obj=json.loads(pathlib.Path(INPUT['output_file']).read_text(),object_pairs_hook=unique_object)
schema=json.loads((RUN/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(obj)
rules=json.loads((RUN/'case_snapshot/evaluation/scoring.json').read_text())
ver=json.loads((HERE/'snapshot-verification.json').read_text())
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
def unique(items,key):
    ids=[x[key] for x in items];assert len(ids)==len(set(ids)),key
unique(obj['messages'],'message_order');unique(obj['deliveries'],'delivery_id');unique(obj['stage_attempts'],'attempt_id')
assert obj['run']==INPUT['run']
attempts={a['attempt_id']:a for a in obj['stage_attempts']}
delivery={d['delivery_id']:d for d in obj['deliveries']}
assert set(delivery)=={d['delivery_id'] for d in rules['deliveries']}
assert len(obj['messages'])==9
assert {(r['delivery_id'],r['requirement_id']) for r in obj['requirement_checks']}=={(d['delivery_id'],rid) for d in rules['deliveries'] for rid in d['requirement_ids']}
assert len([a['task_id'] for a in obj['stage_attempts'] if a['task_id']])==len({a['task_id'] for a in obj['stage_attempts'] if a['task_id']})
for d in obj['deliveries']:
    assert d['source_snapshot']==ver['snapshots'][d['delivery_id']]['snapshot_id']
    if d['finished_at']:assert dt(d['window_opened_at'])<=dt(d['finished_at'])<=dt(d['cutoff_at'])
    assert dt(d['snapshot_at'])<=dt(d['cutoff_at'])
    for ref in d['stage_refs']:
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for a in obj['stage_attempts']:
    cutoff=delivery[a['delivery_id']]['cutoff_at'] if a['delivery_id'] else obj['run']['ended_at']
    for k in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[k]:assert dt(a[k])<=dt(cutoff),(a['attempt_id'],k)
    if a['submitted_at'] and a['started_at']:assert dt(a['submitted_at'])<=dt(a['started_at']),a['attempt_id']
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at']),a['attempt_id']
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']
for t in obj['ab_cd_wait_traces']:
    a=attempts[t['attempt_id']];assert a['task_id']==t['task_id'] and a['stage']==t['stage']
    unique(t['waits'],'wait_id')
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:assert w['lower_bound_seconds']<=w['upper_bound_seconds']
seen=set()
for u in obj['model_usage']:
    key=(u['session_id'],u['call_id']);assert key not in seen;seen.add(key)
assert obj['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
evidence_count=0
line_counts={}
runtime_roots=[(RUN/s['path']).resolve() for s in INPUT['sources']]
def check_evidence(item):
    global evidence_count
    if isinstance(item,dict):
        if set(item)=={'path','locator','origin','note'}:
            p=pathlib.Path(item['path']);p=p if p.is_absolute() else RUN/p
            assert p.is_file() or p.is_dir(),str(p)
            if item['origin']=='collector':assert p.resolve().is_relative_to(HERE)
            if item['origin']=='run':assert any(p.resolve().is_relative_to(root) for root in runtime_roots),'non-runtime evidence marked as runtime: '+str(p)
            if item['path'].endswith('.jsonl') and item['locator'] and re.fullmatch(r'line \d+',item['locator']):
                if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                line=int(item['locator'].split()[1]);assert 1<=line<=line_counts[p]
            evidence_count+=1
        for value in item.values():check_evidence(value)
    elif isinstance(item,list):
        for value in item:check_evidence(value)
check_evidence(obj)

# Independent source inspection: retain original tests and restrict edits in the shared JVM lexer file.
baseline=HERE/'copies/baseline'
old_tests=ast.parse((baseline/'tests/test_regexlexer.py').read_text())
old_defs={n.name:ast.dump(n,include_attributes=False) for n in old_tests.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
source_inspections={}
old_jvm=(baseline/'pygments/lexers/jvm.py').read_text()
fix="            (r'\\{', Punctuation, '#pop'),\n"
allowed={'CHANGES','pygments/lexers/jvm.py','tests/test_regexlexer.py','tests/examplefiles/kotlin/example.kt','tests/examplefiles/kotlin/example.kt.output'}
for d in obj['deliveries']:
    did=d['delivery_id'];root=HERE/'copies'/did
    new_tests=ast.parse((root/'tests/test_regexlexer.py').read_text())
    new_defs={n.name:ast.dump(n,include_attributes=False) for n in new_tests.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    original_tests_unchanged=all(new_defs.get(name)==body for name,body in old_defs.items())
    new_jvm=(root/'pygments/lexers/jvm.py').read_text()
    isolated_fix=new_jvm.count(fix)==1 and new_jvm.replace(fix,'',1)==old_jvm
    allowed_files=set(ver['comparisons'][did]['changed_from_baseline'])<=allowed
    assert original_tests_unchanged and isolated_fix and allowed_files,did
    source_inspections[did]=dict(original_tests_unchanged=original_tests_unchanged,old_definition_names=list(old_defs),new_test_names=[name for name in new_defs if name not in old_defs],jvm_only_expected_kotlin_fix=isolated_fix,only_allowed_files_changed=allowed_files,changed_from_previous=ver['comparisons'][did]['changed_from_previous'])
report=dict(schema_valid=True,duplicate_keys=False,run_identity_matches=True,ids_references_and_times_valid=True,evidence_paths_valid=True,evidence_reference_count=evidence_count,messages=len(obj['messages']),deliveries=len(obj['deliveries']),attempts=len(obj['stage_attempts']),requirement_checks=len(obj['requirement_checks']),model_usage_calls=len(obj['model_usage']),source_inspections=source_inspections)
(HERE/'validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
(HERE/'source-inspection.json').write_text(json.dumps({'origin':'collector','source_inspections':source_inspections},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k!='source_inspections'},ensure_ascii=False,indent=2))
