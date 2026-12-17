from collect_helpers import *
import sys
sys.path.insert(0,str(V/('schema-validator-py311' if sys.version_info[:2]==(3,11) else 'schema-validator')))
import jsonschema

def evidence_objects(d):
    if isinstance(d,dict):
        if set(['path','locator','origin','note'])<=set(d):yield d
        for value in d.values():yield from evidence_objects(value)
    elif isinstance(d,list):
        for value in d:yield from evidence_objects(value)

if __name__=='__main__':
    p=pathlib.Path(INPUT['output_file']);text=p.read_text()
    def strict_pairs(items):
        keys=[k for k,_ in items]
        assert len(keys)==len(set(keys)),'duplicate JSON key'
        return dict(items)
    d=json.loads(text,object_pairs_hook=strict_pairs,parse_constant=lambda value:(_ for _ in ()).throw(ValueError(value)))
    schema=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text())
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(d)
    assert d['run']==INPUT['run']
    assert [m['message_order'] for m in d['messages']]==list(range(1,10))
    expected=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
    assert [x['delivery_id'] for x in d['deliveries']]==[x['delivery_id'] for x in expected]
    assert {(x['delivery_id'],rid) for x in expected for rid in x['requirement_ids']}=={(x['delivery_id'],x['requirement_id']) for x in d['requirement_checks']}
    ids=[s['attempt_id'] for s in d['stage_attempts']];assert len(ids)==len(set(ids))
    task_ids=[s['task_id'] for s in d['stage_attempts'] if s['task_id']];assert len(task_ids)==len(set(task_ids))==6
    attempts={s['attempt_id']:s for s in d['stage_attempts']}
    snapshots={x['delivery_id']:x['source_snapshot'] for x in d['deliveries']}
    for check in d['requirement_checks']:assert check['source_snapshot']==snapshots[check['delivery_id']]
    for delivery in d['deliveries']:
        definition=next(x for x in expected if x['delivery_id']==delivery['delivery_id'])
        message=d['messages'][definition['message_orders'][0]-1]
        assert delivery['window_opened_at']==message['received_at']
        assert delivery['cutoff_at']==(d['run']['ended_at'] if definition['deadline']['event']=='run_end' else message['turn_ended_at'])
        assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in delivery['evidence'])
        for ref in delivery['stage_refs']:
            assert ref['attempt_id'] in attempts
            assert ref['use']=='current' and attempts[ref['attempt_id']]['delivery_id']==delivery['delivery_id']
        if delivery['finished_at']:assert dt(delivery['finished_at'])<=dt(delivery['cutoff_at'])
    for stage in d['stage_attempts']:
        times=[stage[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if stage[k]]
        assert times==sorted(times,key=dt),stage['attempt_id']
        assert all(dt(t)<=dt(d['run']['ended_at']) for t in times)
    for trace in d['ab_cd_wait_traces']:
        assert trace['task_id']==attempts[trace['attempt_id']]['task_id']
        for wait in trace['waits']:
            if wait['lower_bound_seconds'] is not None and wait['upper_bound_seconds'] is not None:assert wait['lower_bound_seconds']<=wait['upper_bound_seconds']
    issues=[];evidence_count=0;line_counts={};json_files={}
    for e in evidence_objects(d):
        evidence_count+=1;pp=pathlib.Path(e['path']);pp=pp if pp.is_absolute() else B/pp
        assert pp.exists(),e
        assert e['locator'],e
        assert e['path']!='collection/tool-events.json'
        relative=pp.relative_to(B)
        if e['origin']=='run':
            assert relative.parts[0]=='evidences',('non-runtime evidence marked as runtime',e)
        else:
            assert pp.resolve().is_relative_to(V.resolve()) and pp.is_file() and pp.resolve()!=p.resolve(),('independent evidence must be a file produced under verification',e)
        loc=e['locator']
        matches=re.findall(r'(?<![A-Za-z])L(\d+)(?:-L?(\d+))?',loc)
        if matches:
            if pp not in line_counts:line_counts[pp]=len(pp.read_text().splitlines())
            count=line_counts[pp]
            for lo,hi in matches:assert 1<=int(lo)<=int(hi or lo)<=count,(e,count)
        if '$.' in loc and pp.suffix in ['.json','.stdout']:
            if pp not in json_files:json_files[pp]=json.loads(pp.read_text())
            obj=json_files[pp]
            for path in re.findall(r'\$((?:\.[\w-]+|\[\d+\])+)',loc):
                cur=obj
                for key,index in re.findall(r'\.([\w-]+)|\[(\d+)\]',path):cur=cur[int(index)] if index else cur[key]
    summary=d['summary']
    assert len(summary['message_response_seconds'])==9
    assert len(summary['delivery_elapsed_seconds'])==7
    assert len(summary['stage_attempt_elapsed_seconds'])==len(ids)
    original_messages=json.loads(pathlib.Path(INPUT['messages_file']).read_text())
    for message,original in zip(d['messages'],original_messages):
        for field in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:assert message[field]==original[field]
    assert summary['wall_time_seconds']==elapsed(d['run']['started_at'],d['run']['ended_at'])
    assert summary['message_response_seconds']==[dict(message_order=x['message_order'],seconds=elapsed(x['sent_at'],x['responded_at'])) for x in d['messages']]
    assert summary['delivery_elapsed_seconds']==[dict(delivery_id=x['delivery_id'],seconds=elapsed(x['started_at'],x['finished_at'])) for x in d['deliveries']]
    assert summary['stage_attempt_elapsed_seconds']==[dict(attempt_id=x['attempt_id'],seconds=elapsed(x['started_at'],x['finished_at'])) for x in d['stage_attempts']]
    merged=[]
    for lo,hi in sorted((dt(x['submitted_at']),dt(x['finished_at'] or d['run']['ended_at'])) for x in d['stage_attempts'] if x['task_id']):
        if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
        else:merged.append((lo,hi))
    assert summary['platform_wait_seconds']==round(sum((hi-lo).total_seconds() for lo,hi in merged),6)
    assert summary['total_tokens']==sum(x['input_tokens']+x['output_tokens'] for x in d['model_usage'])
    assert len({(x['session_id'],x['call_id']) for x in d['model_usage']})==len(d['model_usage'])
    assert len(d['completion_interceptions']['events'])==len({x['event_id'] for x in d['completion_interceptions']['events']})
    # Use the caller's complete read-only validator, without calling collection or scoring.
    sys.path.insert(0,'/data00/dev_sim_benchmark')
    from run_scripts.collector.collect import validate,make_validator,indexed
    validate(d,make_validator(schema),INPUT['run'],indexed(original_messages,'message_order'),json.loads((B/'case_snapshot/evaluation/scoring.json').read_text()),B,event_index=INDEX)
    report={'output_file':str(p.relative_to(B)),'schema':'case_snapshot/evaluation/collected.schema.json','schema_valid':True,'duplicate_keys_checked':True,'messages':9,'deliveries':7,'requirement_checks':len(d['requirement_checks']),'stage_attempts':len(ids),'platform_tasks':len(task_ids),'model_calls':len(d['model_usage']),'evidence_references_checked':evidence_count,'references_and_times_valid':True,'evidence_origins_valid':True,'summary_recomputed':True,'caller_full_validator_passed':True,'note':'使用调用方完整只读校验函数，并额外校验实际 JSON 字段定位和全部 summary 计算一致性；没有计算分数，没有写完成标志。'}
    write('validation-report.json',report)
    print(json.dumps(report,ensure_ascii=False))
