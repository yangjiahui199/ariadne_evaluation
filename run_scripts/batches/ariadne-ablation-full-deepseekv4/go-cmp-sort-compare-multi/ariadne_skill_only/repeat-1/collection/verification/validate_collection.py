import json
from pathlib import Path
import re
from decimal import Decimal
from datetime import datetime
import hashlib
import jsonschema

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
cache = {}

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result

def read(path):
    path = Path(path)
    if path not in cache:
        cache[path] = path.read_text(encoding='utf-8')
    return cache[path]

def parse(path):
    return json.loads(read(path), object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))

def time(s):
    if s is None:
        return None
    match = re.fullmatch(r'(.{19})(?:\.(\d+))?Z', s)
    assert match, s
    seconds = int(datetime.fromisoformat(match[1] + '+00:00').timestamp())
    return Decimal(seconds) + (Decimal('0.' + match[2]) if match[2] else Decimal(0))

def duration(a, b):
    return float(time(b) - time(a)) if a is not None and b is not None else None

inp = parse(HERE.parent/'collect-input.json')
candidate_path = Path(inp['output_file'])
obj = parse(candidate_path)
schema = parse(ROOT/'case_snapshot/evaluation/collected.schema.json')
rules = parse(ROOT/'case_snapshot/evaluation/scoring.json')
index = parse(Path(inp['tool_events_file']))
execution_path = Path(inp['ariadne_execution_file'])
execution = parse(execution_path)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(obj)
assert obj['run'] == inp['run']

refs = []
def walk(x):
    if isinstance(x, dict):
        if {'path','locator','origin','note'} <= x.keys():
            refs.append(x)
        for value in x.values():
            walk(value)
    elif isinstance(x, list):
        for value in x:
            walk(value)
walk(obj)

for evidence in refs:
    target = ROOT/evidence['path']
    assert target.is_file(), evidence
    locator = evidence['locator']
    assert locator, evidence
    assert evidence['path'] != 'collection/tool-events.json', evidence
    lines = read(target).splitlines()
    for start, end in re.findall(r'L(\d+)(?:-L?(\d+))?', locator):
        assert 1 <= int(start) <= len(lines), evidence
        assert not end or int(start) <= int(end) <= len(lines), evidence
    if locator.startswith('$'):
        data = parse(target)
        for expression in locator.split(';'):
            expression = expression.strip()
            if not expression.startswith('$'):
                continue
            value = data
            for name, idx in re.findall(r'\.([^\.\[\]; ]+)|\[(\d+)\]', expression[1:]):
                value = value[name] if name else value[int(idx)]

runtime_messages = parse(Path(inp['messages_file']))
assert len(obj['messages']) == len(runtime_messages) == 9
for message, original in zip(obj['messages'], runtime_messages):
    for field in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:
        assert message[field] == original.get(field), (field, message)
    for before, after in [('sent_at','received_at'),('received_at','responded_at'),('responded_at','turn_ended_at')]:
        if message[before] and message[after]:
            assert time(message[before]) <= time(message[after])
    if message['turn_ended_at']:
        assert time(message['turn_ended_at']) <= time(obj['run']['ended_at'])

attempts = {a['attempt_id']:a for a in obj['stage_attempts']}
assert len(attempts) == len(obj['stage_attempts'])
deliveries = {d['delivery_id']:d for d in obj['deliveries']}
assert set(deliveries) == {r['delivery_id'] for r in rules['deliveries']}
snapshots = parse(HERE/'snapshot-verification.json')
for declared in rules['deliveries']:
    did = declared['delivery_id']
    delivery = deliveries[did]
    order = declared['message_orders'][0]
    message = runtime_messages[order-1]
    snap = next(s for s in inp['delivery_snapshots'] if s['delivery_id'] == did)
    assert delivery['window_opened_at'] == message['received_at']
    expected_cutoff = obj['run']['ended_at'] if declared['deadline']['event'] == 'run_end' else message['turn_ended_at']
    assert delivery['cutoff_at'] == expected_cutoff
    assert delivery['snapshot_at'] == snap['snapshot_at']
    assert delivery['source_snapshot'] == snapshots['deliveries'][did]['source_snapshot']
    assert any((ROOT/e['path']).resolve() == execution_path.resolve() and e['origin']=='collector' for e in delivery['evidence'])
    for entry in snapshots['deliveries'][did]['manifest']:
        file = ROOT/snap['path']/entry['path']
        assert hashlib.sha256(file.read_bytes()).hexdigest() == entry['sha256']
    for ref in delivery['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == did
            assert ref['reused_at'] is None
    if delivery['finished_at']:
        assert time(delivery['finished_at']) <= time(delivery['cutoff_at'])
    if delivery['started_at'] and delivery['finished_at']:
        assert time(delivery['started_at']) <= time(delivery['finished_at'])

expected_checks = {(d['delivery_id'], req) for d in rules['deliveries'] for req in d['requirement_ids']}
checks = {(c['delivery_id'],c['requirement_id']) for c in obj['requirement_checks']}
assert checks == expected_checks and len(checks) == len(obj['requirement_checks'])
for check in obj['requirement_checks']:
    assert check['source_snapshot'] == deliveries[check['delivery_id']]['source_snapshot']

indexed = {(r['session_id'],r['turn_id'],r['call_id']):r for r in index['records']}
platform_tasks = {}
for attempt in obj['stage_attempts']:
    for field in ['submitted_at','started_at','finished_at','result_observed_at']:
        if attempt[field]:
            assert time(attempt[field]) <= time(obj['run']['ended_at'])
    for before, after in [('submitted_at','started_at'),('started_at','finished_at'),('finished_at','result_observed_at')]:
        if attempt[before] and attempt[after]:
            assert time(attempt[before]) <= time(attempt[after]), attempt['attempt_id']
    ref = attempt['parameters'].get('tool_event_ref')
    if ref:
        key = (ref['session_id'],ref['turn_id'],ref['call_id'])
        assert key in indexed
        record = indexed[key]
        assert attempt['submitted_at'] == record['submitted_at'], attempt['attempt_id']
        if attempt['task_id'] is None and ref['scope']=='command_container':
            assert attempt['started_at'] is None and attempt['finished_at'] is None, attempt['attempt_id']
            assert attempt['parameters']['command']==record['command']
            for field in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert attempt['parameters']['command_interval'][field]==record[field]
            assert attempt['result_observed_at']==record['result_observed_at']
        if attempt['task_id'] is None and ref['scope']=='stage_command':
            assert attempt['started_at']==record['started_at'], attempt['attempt_id']
            assert attempt['finished_at']==record['finished_at'], attempt['attempt_id']
            assert attempt['result_observed_at']==record['result_observed_at'], attempt['attempt_id']
        if attempt['task_id'] is None and attempt['stage']=='ci.unit_test':
            command=record['command']
            assert attempt['parameters']['command']==command
            mixed=bool(re.search(r'\bgofmt\b|\bgo\s+build\b',command))
            assert ref['scope']==('command_container' if mixed else 'stage_command'), attempt['attempt_id']
            if mixed:
                assert attempt['started_at'] is None and attempt['finished_at'] is None
            else:
                assert attempt['started_at']==record['started_at'], attempt['attempt_id']
                assert attempt['finished_at']==record['finished_at'], attempt['attempt_id']
            assert attempt['result_observed_at']==record['result_observed_at']
            for field in ['submitted_at','started_at','finished_at','result_observed_at']:
                assert attempt['parameters']['command_interval'][field]==record[field]
    if attempt['task_id']:
        assert attempt['task_id'] not in platform_tasks
        platform_tasks[attempt['task_id']] = attempt
        terminal_candidates = []
        for evidence in attempt['evidence']:
            if evidence['origin']!='run' or not evidence['path'].endswith('.jsonl'):
                continue
            for line in re.findall(r'L(\d+)', evidence['locator']):
                item = json.loads(read(ROOT/evidence['path']).splitlines()[int(line)-1])
                q = item.get('payload',{})
                if q.get('type') != 'function_call_output':
                    continue
                try:
                    payload = json.loads(q.get('output',''))
                except (ValueError, TypeError):
                    continue
                if payload.get('id') == attempt['task_id'] and payload.get('status') == 'succeeded':
                    terminal_candidates.append((item['timestamp'],payload))
        matches = [(ts, v) for ts, v in terminal_candidates if ts == attempt['result_observed_at']]
        assert matches, attempt['attempt_id']
        ts, result = matches[0]
        for field in ['started_at','finished_at']:
            assert attempt[field] == result[field], (attempt['attempt_id'],field)
        assert attempt['platform_status'] == result['status']
        assert attempt['parameters']['raw_result'] == result['result']
assert len(platform_tasks) == 6

for trace in obj['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert attempt['task_id'] == trace['task_id'] and attempt['stage'] == trace['stage']
    assert len({w['wait_id'] for w in trace['waits']}) == len(trace['waits'])
    for wait in trace['waits']:
        assert wait['started_at'] is None and wait['finished_at'] is None
        assert wait['lower_bound_seconds'] <= wait['upper_bound_seconds']

usage_ids=set()
for usage in obj['model_usage']:
    key=(usage['session_id'],usage['call_id'])
    assert key not in usage_ids
    usage_ids.add(key)
    evidence=usage['evidence'][0]
    line=int(re.search(r'L(\d+)',evidence['locator'])[1])
    q=json.loads(read(ROOT/evidence['path']).splitlines()[line-1])['payload']
    values=q['info']['last_token_usage']
    for field in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']:
        assert usage[field] == values[field]
    assert usage['session_id'] == q['context']['contextUsage']['threadId']
    assert usage['call_id'].split('/')[-1] == q['context']['contextUsage']['responseId']

summary=obj['summary']
assert summary['wall_time_seconds'] == duration(obj['run']['started_at'],obj['run']['ended_at'])
assert summary['message_response_seconds'] == [dict(message_order=m['message_order'],seconds=duration(m['sent_at'],m['responded_at'])) for m in obj['messages']]
assert summary['delivery_elapsed_seconds'] == [dict(delivery_id=d['delivery_id'],seconds=duration(d['started_at'],d['finished_at'])) for d in obj['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [dict(attempt_id=a['attempt_id'],seconds=duration(a['started_at'],a['finished_at'])) for a in obj['stage_attempts']]
assert summary['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in obj['model_usage'])
intervals=sorted((time(a['submitted_at']),time(a['finished_at'] or obj['run']['ended_at'])) for a in platform_tasks.values())
merged=[]
for start,end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1]=(merged[-1][0],max(merged[-1][1],end))
    else:
        merged.append((start,end))
expected_wait=float(sum((end-start for start,end in merged),Decimal(0)))
assert summary['platform_wait_seconds'] == expected_wait
diagnostic=parse(HERE.parent/'validation-error.json')
diagnostic_expected=re.search(r'expected ([\d.]+)',diagnostic['reason'])
if diagnostic_expected:
    assert expected_wait==float(diagnostic_expected[1])
if 'direct stage command is not a mixed command_container' in diagnostic['reason']:
    attempt_id=diagnostic['reason'].split(':',1)[0]
    corrected=attempts[attempt_id]
    assert corrected['parameters']['tool_event_ref']['scope']=='stage_command'
    assert corrected['started_at'] is not None and corrected['finished_at'] is not None
if 'mixed/complex command cannot supply exact stage timing' in diagnostic['reason']:
    attempt_id=diagnostic['reason'].split(':',1)[0]
    corrected=attempts[attempt_id]
    assert corrected['parameters']['tool_event_ref']['scope']=='command_container'
    assert corrected['started_at'] is None and corrected['finished_at'] is None
    assert corrected['parameters']['command_interval']['started_at'] is not None
    assert corrected['parameters']['command_interval']['finished_at'] is not None

report={'schema':'passed','evidence_references_checked':len(refs),'evidence_locations':'passed','run_messages_delivery_snapshots':'passed','stage_and_platform_times':'passed','local_test_scope_and_raw_command_times':'passed','all_summary_fields':'passed','token_values_and_deduplication':'passed','ids_and_cross_references':'passed','platform_wait_seconds':expected_wait,'platform_wait_formula':'本次唯一task_id的[submitted_at, finished_at]区间并集；未终态截到run.ended_at；保留原始小数精度','messages':len(obj['messages']),'deliveries':len(obj['deliveries']),'stage_attempts':len(obj['stage_attempts']),'requirement_checks':len(obj['requirement_checks']),'platform_tasks':len(platform_tasks),'model_usage_records':len(obj['model_usage']),'output_file':str(candidate_path)}
(HERE/'validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
