import json, re, hashlib
from pathlib import Path
from datetime import datetime,timezone
import jsonschema

V=Path(__file__).resolve().parent
inp=json.loads((V.parent/'collect-input.json').read_text());R=Path(inp['run_dir'])
def strict_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:raise ValueError('duplicate JSON key: '+key)
        obj[key]=value
    return obj
def reject_constant(value):
    raise ValueError('non-finite JSON number: '+value)
D=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=strict_object,parse_constant=reject_constant);S=json.loads((Path(inp['case_root'])/'evaluation/collected.schema.json').read_text())
errors=[];evidence_count=0;raw_paths=set()
for e in jsonschema.Draft202012Validator(S,format_checker=jsonschema.FormatChecker()).iter_errors(D):errors.append({'kind':'schema','path':list(e.path),'reason':e.message})
def walk(o):
    global evidence_count
    if isinstance(o,dict):
        if set(o)=={'path','locator','origin','note'}:
            evidence_count+=1;p=(R/o['path']).resolve();loc=o['locator']
            if not p.is_file():errors.append({'kind':'missing_evidence','evidence':o});return
            if o['origin']=='collector' and not p.is_relative_to(Path(inp['verification_dir']).resolve()):
                errors.append({'kind':'independent_evidence_outside_verification','evidence':o})
            if o['origin']=='run' and not p.is_relative_to((R/'evidences').resolve()):
                errors.append({'kind':'runtime_evidence_outside_archive','evidence':o})
            if not loc:errors.append({'kind':'missing_locator','evidence':o});return
            if 'tool-events.json' in o['path']:errors.append({'kind':'index_as_evidence','evidence':o})
            if o['origin']=='run':raw_paths.add(o['path'])
            match=re.match(r'L(\d+)(?:-L(\d+))?',loc)
            if match:
                count=sum(1 for _ in p.open());a=int(match[1]);b=int(match[2] or match[1])
                if not 1<=a<=b<=count:errors.append({'kind':'bad_line_locator','evidence':o,'lines':count})
            if '$' in loc and p.suffix in ['.json','.stdout']:
                data=json.loads(p.read_text())
                for part in loc.split('; '):
                    if not part.startswith('$'):continue
                    try:
                        filtered=re.fullmatch(r'\$\.([A-Za-z_][A-Za-z_0-9]*)\[\?\(@\.([A-Za-z_][A-Za-z_0-9]*)==(\d+)\)\]',part)
                        if filtered:
                            matches=[row for row in data[filtered[1]] if row.get(filtered[2])==int(filtered[3])]
                            if not matches:raise KeyError('JSON filter matched no records: '+part)
                        else:
                            value=data;tokens=re.findall(r'\["([^\"]+)"\]|\[(\d+)\]|\.([A-Za-z_][A-Za-z_0-9]*)',part)
                            for key,index,field in tokens:value=value[int(index)] if index else value[key or field]
                    except (KeyError,IndexError,TypeError) as e:errors.append({'kind':'bad_json_locator','evidence':o,'part':part,'error':str(e)})
        else:
            for value in o.values():walk(value)
    elif isinstance(o,list):
        for item in o:walk(item)
walk(D)
assert (V/'input-evidence.json').read_bytes()==(V.parent/'collect-input.json').read_bytes()

# Referential and declared-item completeness, independent of scoring.
scoring=json.loads((R/'case_snapshot/evaluation/scoring.json').read_text())
assert D['run']==inp['run']
assert [m['message_order'] for m in D['messages']]==list(range(1,10))
assert [d['delivery_id'] for d in D['deliveries']]==[d['delivery_id'] for d in scoring['deliveries']]
assert {(c['delivery_id'],c['requirement_id']) for c in D['requirement_checks']}=={(d['delivery_id'],r) for d in scoring['deliveries'] for r in d['requirement_ids']}
attempt_ids=[a['attempt_id'] for a in D['stage_attempts']];assert len(attempt_ids)==len(set(attempt_ids))
task_ids=[a['task_id'] for a in D['stage_attempts'] if a['task_id']];assert len(task_ids)==len(set(task_ids))
for d in D['deliveries']:
    assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
    assert all(s['attempt_id'] in attempt_ids for s in d['stage_refs'])
    assert all(s['use']=='current' and s['reused_at'] is None for s in d['stage_refs'])
    mo=next(x['message_orders'][0] for x in scoring['deliveries'] if x['delivery_id']==d['delivery_id'])
    original=json.loads(Path(inp['messages_file']).read_text())[mo-1]
    assert d['window_opened_at']==original['received_at']
    deadline=next(x['deadline']['event'] for x in scoring['deliveries'] if x['delivery_id']==d['delivery_id'])
    assert d['cutoff_at']==(inp['run']['ended_at'] if deadline=='run_end' else original['turn_ended_at'])
    assert d['snapshot_at']==next(x['snapshot_at'] for x in inp['delivery_snapshots'] if x['delivery_id']==d['delivery_id'])
    assert all(a['delivery_id']==d['delivery_id'] for a in D['stage_attempts'] if a['attempt_id'] in {r['attempt_id'] for r in d['stage_refs']})
assert D['messages']==[{**{k:m[k] for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']},'evidence':D['messages'][m['message_order']-1]['evidence']} for m in json.loads(Path(inp['messages_file']).read_text())]
for c in D['requirement_checks']:
    assert c['source_snapshot']==next(x['source_snapshot'] for x in D['deliveries'] if x['delivery_id']==c['delivery_id'])

# Verify index-provided local command timestamps against referenced original events.
index=json.loads(Path(inp['tool_events_file']).read_text())['records'];bycall={(r['session_id'],r['turn_id'],r['call_id']):r for r in index};cache={}
def event(path,line):
    if path not in cache:cache[path]=[json.loads(l) for l in (R/path).read_text().splitlines()]
    return cache[path][line-1]
verified=set();missing_precise=[]
for a in D['stage_attempts']:
    refs=a['parameters'].get('tool_events',[a['parameters']['tool_event_ref']])
    if 'terminal_tool_event_ref' in a['parameters']:refs=refs+[a['parameters']['terminal_tool_event_ref']]
    for ref in refs:
        key=tuple(ref[x] for x in ['session_id','turn_id','call_id'])
        if key in verified:continue
        r=bycall[key];verified.add(key)
        subref=r['evidence']['submitted_at'][0];sub=event(subref['path'],subref['line'])
        assert sub['payload']['type']=='function_call' and sub['payload']['call_id']==r['call_id'] and sub['timestamp']==r['submitted_at']
        obs=r['evidence'].get('result_observed_at',[])
        assert not obs or any(event(x['path'],x['line'])['payload'].get('call_id')==r['call_id'] for x in obs)
        if r['result_observed_at']:
            assert any(event(x['path'],x['line'])['timestamp']==r['result_observed_at'] for x in obs)
        for field,msfield in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
            if r[field]:
                entries=r['evidence'].get(field,[]);candidates=[event(x['path'],x['line']) for x in entries];found=False
                for raw in candidates:
                    pl=raw.get('payload',{});ms=pl.get(msfield)
                    if ms is not None:
                        calculated=datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
                        if calculated!=r[field]:errors.append({'kind':'local_time_conflict','call_id':r['call_id'],'field':field,'raw':calculated,'index':r[field]})
                        found=True
                if not found:missing_precise.append({'call_id':r['call_id'],'field':field})

# All summary rows and values are recalculated, including absent boundaries.
def moment(s):
    return datetime.fromisoformat(re.sub(r'(\.\d{6})\d+(?=Z)',r'\1',s).replace('Z','+00:00')) if s else None
def elapsed(a,b):
    return round((moment(b)-moment(a)).total_seconds(),6) if a and b and moment(b)>=moment(a) else None
summary=D['summary']
assert summary['wall_time_seconds']==elapsed(D['run']['started_at'],D['run']['ended_at'])
assert summary['message_response_seconds']==[{'message_order':m['message_order'],'seconds':elapsed(m['sent_at'],m['responded_at'])} for m in D['messages']]
assert summary['delivery_elapsed_seconds']==[{'delivery_id':d['delivery_id'],'seconds':elapsed(d['started_at'],d['finished_at'])} for d in D['deliveries']]
assert summary['stage_attempt_elapsed_seconds']==[{'attempt_id':a['attempt_id'],'seconds':elapsed(a['started_at'],a['finished_at'])} for a in D['stage_attempts']]
intervals=sorted((moment(a['submitted_at']),moment(a['finished_at'] or D['run']['ended_at'])) for a in D['stage_attempts'] if a['task_id'])
merged=[]
for begin,end in intervals:
    if merged and begin<=merged[-1][1]:merged[-1][1]=max(end,merged[-1][1])
    else:merged.append([begin,end])
assert summary['platform_wait_seconds']==round(sum((b-a).total_seconds() for a,b in merged),6)
assert summary['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in D['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in D['model_usage']})==len(D['model_usage'])
for u in D['model_usage']:
    ev=u['evidence'][0];line=int(re.match(r'L(\d+)',ev['locator'])[1]);raw=event(ev['path'],line)
    assert raw['payload']['type']=='token_count'
    counts=raw['payload']['info']['last_token_usage']
    assert all(u[k]==counts[k] for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens'])
    assert u['call_id']==f"token_count:ordinal:{raw['ordinal']}"
for a in D['stage_attempts']:
    if a['parameters']['tool_event_ref']['scope']=='command_container' and not a['task_id']:
        assert a['started_at'] is None and a['finished_at'] is None
    if a['finished_at']:assert moment(a['finished_at'])<=moment(D['run']['ended_at'])
    if a['result_observed_at']:assert moment(a['result_observed_at'])<=moment(D['run']['ended_at'])

# Inspect every local stage's timing attribution, not just the reported call.
scope_audit=json.loads((V/'command-scope-audit.json').read_text())
scope_bycall={(x['tool_event_ref']['session_id'],x['tool_event_ref']['turn_id'],x['tool_event_ref']['call_id']):x for x in scope_audit}
simple_tests=0;contained_tests=0
for a in D['stage_attempts']:
    ref=a['parameters']['tool_event_ref'];key=tuple(ref[x] for x in ['session_id','turn_id','call_id']);r=bycall[key]
    if not a['task_id'] and ref['scope']=='stage_command':
        assert r['scope_hint']!='command_container',('mixed/complex command cannot supply exact stage timing',a['attempt_id'])
        assert a['started_at']==r['started_at'] and a['finished_at']==r['finished_at']
    if a['stage']=='ci.unit_test':
        audit=scope_bycall[key];assert audit['tool_event_ref']==ref
        rawargs=json.loads(event(r['evidence']['submitted_at'][0]['path'],r['evidence']['submitted_at'][0]['line'])['payload']['arguments'])
        assert a['parameters']['command']==rawargs['command']==r['command']
        assert a['parameters']['command_scope_analysis']==audit['classification']
        commands=audit['classification']['executable_commands']
        if ref['scope']=='stage_command':
            assert sum(c==['go','test'] for c in commands)==1
            support=audit['classification']['test_support_commands']
            assert all(c==['go','test'] or c in support for c in commands)
            simple_tests+=1
        else:
            assert ref['scope']=='command_container' and a['started_at'] is None and a['finished_at'] is None
            assert a['parameters']['command_interval']==audit['command_interval']=={k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
            contained_tests+=1
    if not a['task_id'] and ref['scope']=='action_sequence':
        rs=[bycall[tuple(t[x] for x in ['session_id','turn_id','call_id'])] for t in a['parameters']['tool_events']]
        assert len(rs)>1
        assert a['submitted_at']==rs[0]['submitted_at'] and a['started_at']==rs[0]['started_at']
        assert a['finished_at']==rs[-1]['finished_at'] and a['result_observed_at']==rs[-1]['result_observed_at']
    if a['task_id']:
        finalref=a['parameters']['terminal_tool_event_ref'];finalcall=bycall[tuple(finalref[x] for x in ['session_id','turn_id','call_id'])]
        strings=[event(x['path'],x['line'])['payload']['output'] for x in finalcall['evidence']['result_observed_at']]
        actual=[];decoder=json.JSONDecoder()
        for text in strings:
            for match in re.finditer(r'\{',text):
                try:obj,_=decoder.raw_decode(text[match.start():])
                except ValueError:continue
                if isinstance(obj,dict) and obj.get('id')==a['task_id'] and 'created_at' in obj:actual.append(obj)
        assert actual
        final=actual[-1]
        assert a['platform_status']==final['status']
        assert a['submitted_at']==r['submitted_at'] and a['started_at']==final['started_at'] and a['finished_at']==final['finished_at'] and a['result_observed_at']==finalcall['result_observed_at']
        assert all(a['parameters'][k]==v for k,v in final['parameters'].items())
        if a['stage']=='ci.compile':assert a['artifact_id']==final['result']['artifact']
        if a['stage']=='ci.deploy':assert a['artifact_id']==final['result']['artifact'] and a['deployment_id']==final['result']['deployment'] and final['result']['healthy'] is True
        if a['stage']=='ci.functional_test':assert final['result']['verdict']=='passed'

replay=json.loads((V/'source-replay.json').read_text());inspection=json.loads((V/'snapshot-inspection.json').read_text())
assert all(x['equal'] for x in replay['delivery_matches'])
for d in D['deliveries']:
    assert d['source_snapshot']==next(x['source_snapshot'] for x in inspection if x['delivery_id']==d['delivery_id'])
for e in D['completion_interceptions']['events']:
    ev=e['evidence'][0];line=int(re.match(r'L(\d+)',ev['locator'])[1]);before=event(ev['path'],line);gate=event(ev['path'],line+1);after=event(ev['path'],line+2)
    assert before['type']=='routing.decided' and before['decision']['action']=='end'
    assert gate['type']=='completion_gate.evaluated' and gate['status']=='incomplete_continue' and gate['completion_gate_id']==e['event_id'] and gate['created_at']==e['occurred_at']
    assert after['type']=='routing.decided' and after['decision']['action']=='next'

report={'schema_valid':not any(e['kind']=='schema' for e in errors),'collector_origin_confined_to_verification':not any(e['kind']=='independent_evidence_outside_verification' for e in errors),'input_copy_sha256':hashlib.sha256((V/'input-evidence.json').read_bytes()).hexdigest(),'all_summaries_recomputed':True,'evidence_references_checked':evidence_count,'distinct_raw_evidence_files':len(raw_paths),
        'actual_local_calls_verified':len(verified),'local_times_without_direct_ms_payload':missing_precise,
        'messages':len(D['messages']),'deliveries':len(D['deliveries']),'stage_attempts':len(D['stage_attempts']),
        'model_usage_records':len(D['model_usage']),'platform_tasks':len(task_ids),'single_test_commands_with_original_times':simple_tests,'mixed_test_commands_with_separate_intervals':contained_tests,'platform_times_verified_from_raw_responses':len(task_ids),'errors':errors}
(V/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
if errors:raise SystemExit(1)
