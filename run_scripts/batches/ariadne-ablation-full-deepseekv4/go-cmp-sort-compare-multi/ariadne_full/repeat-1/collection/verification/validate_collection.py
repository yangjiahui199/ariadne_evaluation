from evidence_helpers import *
import sys
if sys.version_info[:2] == (3, 13):
    sys.path.insert(0, str(V/'validation-deps'))
import jsonschema

path=pathlib.Path(I['output_file'])
d=json.loads(path.read_text())
jsonschema.Draft202012Validator(json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text()),format_checker=jsonschema.FormatChecker()).validate(d)
count=0
bad=[]
line_counts={}
def walk(obj):
    global count
    if isinstance(obj,dict):
        if all(k in obj for k in ['path','locator','origin','note']):
            count+=1
            p=pathlib.Path(obj['path'])
            p=p if p.is_absolute() else B/p
            if not p.exists():bad.append({'evidence':obj,'error':'missing file'})
            elif not obj['locator']:bad.append({'evidence':obj,'error':'missing locator'})
            else:
                for match in re.finditer(r'\bL(\d+)(?:-L?(\d+))?',obj['locator']):
                    first=int(match[1]);last=int(match[2] or match[1])
                    if p not in line_counts:line_counts[p]=len(p.read_text().splitlines())
                    if not 1<=first<=last<=line_counts[p]:bad.append({'evidence':obj,'error':'line locator out of range'})
        for value in obj.values():walk(value)
    elif isinstance(obj,list):
        for value in obj:walk(value)
walk(d)
assert not bad,bad[:3]

# Independently confirm the navigation index's times against raw call and CommandExecution events.
timing_errors=[];checked=0
for t in T:
    submitted=event(t['evidence']['submitted_at'][0])
    assert submitted['payload']['call_id']==t['call_id']
    assert dt(submitted['timestamp'])==dt(t['submitted_at'])
    for key,rawkey in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        if not t[key] or t['conflicts']:continue
        vals=[]
        for r in t['evidence'].get(key,[]):
            e=event(r);payload=e.get('payload',{});item=payload.get('item',{})
            rawtime=payload.get(rawkey,item.get(rawkey))
            if item.get('type')=='CommandExecution' and rawtime is not None:
                assert item['id']==t['call_id']
                vals.append(datetime.datetime.fromtimestamp(rawtime/1000,datetime.timezone.utc))
        if vals and not any(abs((v-dt(t[key])).total_seconds())<0.001 for v in vals):timing_errors.append({'call_id':t['call_id'],'field':key})
        if vals:checked+=1
    for o in t['observations']:
        raw=event(o)
        assert raw['payload']['call_id']==t['call_id']
        assert dt(raw['timestamp'])==dt(o['timestamp'])
assert not timing_errors,timing_errors

mutations=[]
for t in T:
    if message_order(t)!=9 or t['name'] not in ['Write','Edit']:continue
    target=args(t).get('file_path','')
    if '/workspace/cmp/' in target or target.endswith('/workspace/go.mod'):
        mutations.append({'call_id':t['call_id'],'file_path':target})
assert not mutations,mutations
# Run the same complete, read-only validator used by the caller. Importing
# these validation functions neither dispatches tasks nor writes success flags.
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate, make_validator
validate(d, make_validator(json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())), I['run'], {m['message_order']:m for m in M}, S, B, event_index=json.loads(pathlib.Path(I['tool_events_file']).read_text()))
assert (V/'collect-input-evidence.json').read_bytes()==(B/'collection/collect-input.json').read_bytes()
summary={
    'schema_valid':True,'all_evidence_paths_exist':True,'all_line_locators_valid':True,
    'evidence_reference_count':count,'raw_command_time_fields_checked':checked,
    'tool_call_records_checked':len(T),'t9_source_write_edit_events':mutations,
    't8_t9_all_48_files_equal':json.loads((V/'forensic-audit.json').read_text())['t8_t9_identical'],
    'planned_messages':len(d['messages']),'declared_deliveries':len(d['deliveries']),
    'declared_requirement_checks':len(d['requirement_checks']),
    'caller_full_validation_passed':True,'entry_evidence_copy_matches_original':True,
    'stage_attempts':len(d['stage_attempts']),'platform_task_ids_unique':len({a['task_id'] for a in d['stage_attempts'] if a['task_id']})==sum(bool(a['task_id']) for a in d['stage_attempts'])
}
(V/'validation.log').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(summary,ensure_ascii=False,indent=2))
