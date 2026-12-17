import collections
import hashlib
import json
import math
import re
from datetime import datetime
from pathlib import Path
import jsonschema

V = Path(__file__).resolve().parent
B = V.parent.parent
entry = json.load(open(B / 'collection/collect-input.json'))
output = Path(entry['output_file'])
candidate = json.load(open(output))
before = json.loads(json.dumps(candidate))
schema = json.load(open(B / 'case_snapshot/evaluation/collected.schema.json'))
scoring = json.load(open(B / 'case_snapshot/evaluation/scoring.json'))
messages = json.load(open(entry['messages_file']))
index = json.load(open(entry['tool_events_file']))['records']
refs = []

def walk(x, at='$'):
    if isinstance(x, dict):
        if set(x) == {'path', 'locator', 'origin', 'note'}:
            refs.append((at, x))
        for k, val in x.items():
            walk(val, at + '.' + k)
    elif isinstance(x, list):
        for i, val in enumerate(x):
            walk(val, at + '[' + str(i) + ']')

walk(candidate)
repairs = []
reference = V / 'collect-input-reference.json'
reference.write_bytes((B / 'collection/collect-input.json').read_bytes())
assert reference.read_bytes() == (B / 'collection/collect-input.json').read_bytes()
reference_path = str(reference.relative_to(B))
for at, ref in refs:
    p = Path(ref['path'])
    p = p if p.is_absolute() else B / p
    if p.resolve() == (B / 'collection/collect-input.json').resolve():
        assert ref['origin'] == 'collector'
        old = dict(ref)
        ref['path'] = reference_path
        ref['note'] = '收集器在 verification 保存的原入口逐字节副本；提供当轮归档定位和确认时间，非新增运行事件；archive_tree_sha256 非运行时 source_snapshot'
        repairs.append({'candidate_location': at, 'old': old, 'new': dict(ref)})
assert len(repairs) == 7

jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(candidate)
assert candidate['run'] == entry['run']
assert len(candidate['messages']) == len(messages) == 9
for actual, raw in zip(candidate['messages'], messages):
    for k in ['message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at']:
        assert actual[k] == raw.get(k), (k, actual, raw)

def dt(x):
    return datetime.fromisoformat(x.replace('Z', '+00:00')) if x else None

def diff(start, end):
    return round((dt(end) - dt(start)).total_seconds(), 6) if start and end else None

def resolve_json(value, path):
    assert path.startswith('$'), path
    pos = 1
    while pos < len(path):
        if path[pos] == '.':
            m = re.match(r'\.([^\.\[\]]+)', path[pos:])
            assert m, path
            value = value[m[1]]
        elif path[pos] == '[':
            m = re.match(r'\[(\d+)\]', path[pos:])
            assert m, path
            value = value[int(m[1])]
        else:
            raise AssertionError(path)
        pos += len(m[0])
    return value

file_cache = {}
locator_count = collections.Counter()
for at, ref in refs:
    p = Path(ref['path'])
    p = (p if p.is_absolute() else B / p).resolve()
    assert p.is_file(), (at, p)
    assert p.is_relative_to(B.resolve()), (at, p)
    assert ref['locator'], at
    assert p != (B / 'collection/tool-events.json').resolve(), at
    if ref['origin'] == 'run':
        assert p.is_relative_to((B / 'evidences').resolve()), (at, p)
    if ref['origin'] == 'collector':
        assert p.is_relative_to(V.resolve()), ('independent evidence must be produced under verification', at, p)
    if p.is_relative_to((B / 'collection').resolve()):
        assert ref['origin'] == 'collector', (at, p)
    if p not in file_cache:
        file_cache[p] = p.read_text().splitlines()
    lines = file_cache[p]
    line_matches = list(re.finditer(r'\bL(\d+)(?:-L?(\d+))?', ref['locator']))
    for m in line_matches:
        lo, hi = int(m[1]), int(m[2] or m[1])
        assert 1 <= lo <= hi <= len(lines), (at, p, ref['locator'])
        locator_count['line_ranges'] += 1
    jsonpaths = [s.strip() for s in ref['locator'].split(';') if s.strip().startswith('$')]
    if jsonpaths:
        if line_matches:
            assert len(line_matches) == 1 and line_matches[0][2] is None
            value = json.loads(lines[int(line_matches[0][1]) - 1])
        else:
            value = json.loads('\n'.join(lines))
        for path in jsonpaths:
            resolve_json(value, path)
            locator_count['json_fields'] += 1
    seq_match = re.search(r'\bseq=(\d+)', ref['locator'])
    if seq_match:
        assert line_matches
        event = json.loads(lines[int(line_matches[0][1]) - 1])
        assert event['seq'] == int(seq_match[1]), (at, p)
        locator_count['event_sequences'] += 1

by_attempt = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(by_attempt) == len(candidate['stage_attempts'])
by_tool = {(r['session_id'], r['turn_id'], r['call_id']): r for r in index}
assert len(by_tool) == len(index)
tool_ref_count = 0

def tool_refs(x):
    global tool_ref_count
    if isinstance(x, dict):
        if {'session_id', 'turn_id', 'call_id', 'scope'} <= set(x):
            assert (x['session_id'], x['turn_id'], x['call_id']) in by_tool, x
            assert x['scope'] in ['stage_command', 'command_container', 'action_sequence'], x
            tool_ref_count += 1
        for val in x.values():
            tool_refs(val)
    elif isinstance(x, list):
        for val in x:
            tool_refs(val)

tool_refs(candidate)
for a in candidate['stage_attempts']:
    assert (a['task_id'] is None) == (a['platform_status'] is None)
    assert not a['started_at'] or not a['finished_at'] or dt(a['started_at']) <= dt(a['finished_at'])
    for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        assert not a[key] or dt(a[key]) <= dt(candidate['run']['ended_at']), (a['attempt_id'], key)
    if a['delivery_id'] is not None:
        decl = next(d for d in scoring['deliveries'] if d['delivery_id'] == a['delivery_id'])
        assert a['message_order'] in decl['message_orders']
    if 'tool_event_ref' in a['parameters']:
        ref = a['parameters']['tool_event_ref']
        r = by_tool[(ref['session_id'], ref['turn_id'], ref['call_id'])]
        assert a['submitted_at'] == r['submitted_at']
    ci = a['parameters'].get('command_interval')
    if ci and a['parameters'].get('tool_event_ref'):
        ref = a['parameters']['tool_event_ref']
        r = by_tool[(ref['session_id'], ref['turn_id'], ref['call_id'])]
        assert ci == {k: r[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']}
tasks = [a['task_id'] for a in candidate['stage_attempts'] if a['task_id']]
assert len(tasks) == len(set(tasks))

assert [d['delivery_id'] for d in candidate['deliveries']] == [d['delivery_id'] for d in scoring['deliveries']]
expected_checks = [(d['delivery_id'], req) for d in scoring['deliveries'] for req in d['requirement_ids']]
assert [(c['delivery_id'], c['requirement_id']) for c in candidate['requirement_checks']] == expected_checks
delivery_map = {d['delivery_id']: d for d in candidate['deliveries']}
for actual, decl in zip(candidate['deliveries'], scoring['deliveries']):
    m = messages[decl['message_orders'][0] - 1]
    assert actual['window_opened_at'] == m['received_at']
    assert actual['cutoff_at'] == (candidate['run']['ended_at'] if decl['deadline']['event'] == 'run_end' else m['turn_ended_at'])
    assert not actual['snapshot_at'] or not actual['cutoff_at'] or dt(actual['snapshot_at']) <= dt(actual['cutoff_at'])
    assert not actual['finished_at'] or dt(actual['finished_at']) <= dt(actual['cutoff_at'])
    assert any(r['origin'] == 'collector' and (B / r['path']).resolve() == Path(entry['ariadne_execution_file']).resolve() for r in actual['evidence'])
    for ref in actual['stage_refs']:
        assert ref['attempt_id'] in by_attempt
        if ref['use'] == 'current':
            assert ref['reused_at'] is None
            assert by_attempt[ref['attempt_id']]['delivery_id'] == actual['delivery_id']
for check in candidate['requirement_checks']:
    assert check['source_snapshot'] == delivery_map[check['delivery_id']]['source_snapshot']
for trace in candidate['ab_cd_wait_traces']:
    a = by_attempt[trace['attempt_id']]
    assert trace['task_id'] == a['task_id'] and trace['stage'] == a['stage']

# Check all preserved snapshot bindings without rerunning any business tests.
audit = json.load(open(V / 'snapshot-audit.json'))
for d in candidate['deliveries']:
    ar = audit[d['delivery_id']]
    assert d['source_snapshot'] == ar['source_snapshot']
    for e in ar['entries']:
        original = B / ar['archive_path'] / e['path']
        copied = V / 'snapshots' / d['delivery_id'] / e['path']
        assert hashlib.sha256(original.read_bytes()).hexdigest() == e['sha256']
        assert original.read_bytes() == copied.read_bytes()
assert audit['t8_t9_identical'] is True
assert delivery_map['candidate-audit']['source_snapshot'] == delivery_map['final-release']['source_snapshot']

usage_ids = [(u['session_id'], u['call_id']) for u in candidate['model_usage']]
assert len(usage_ids) == len(set(usage_ids))
for u in candidate['model_usage']:
    r = u['evidence'][0]
    p = (B / r['path']).resolve()
    line = int(re.match(r'L(\d+)', r['locator'])[1])
    lu = json.loads(file_cache[p][line - 1])['payload']['info']['last_token_usage']
    for k in ['input_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'output_tokens', 'reasoning_output_tokens']:
        assert u[k] == lu.get(k)
summary = candidate['summary']
assert summary['wall_time_seconds'] == diff(candidate['run']['started_at'], candidate['run']['ended_at'])
assert summary['message_response_seconds'] == [{'message_order':m['message_order'], 'seconds':diff(m['sent_at'], m['responded_at'])} for m in candidate['messages']]
assert summary['delivery_elapsed_seconds'] == [{'delivery_id':d['delivery_id'], 'seconds':diff(d['started_at'], d['finished_at'])} for d in candidate['deliveries']]
assert summary['stage_attempt_elapsed_seconds'] == [{'attempt_id':a['attempt_id'], 'seconds':diff(a['started_at'], a['finished_at'])} for a in candidate['stage_attempts']]
intervals = sorted((dt(a['submitted_at']), dt(a['finished_at'] or candidate['run']['ended_at'])) for a in candidate['stage_attempts'] if a['task_id'] and a['submitted_at'])
merged = []
for start, end in intervals:
    if merged and start <= merged[-1][1]:
        merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
    else:
        merged.append((start, end))
assert summary['platform_wait_seconds'] == (round(sum((e-s).total_seconds() for s,e in merged), 6) if merged else None)
assert summary['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in candidate['model_usage'])
usage_audit = json.load(open(V / 'usage-audit.json'))
assert summary['token_usage_complete'] == (not usage_audit['missing_sessions'] and not usage_audit['extra_sessions'] and all(s['final_cumulative_tokens'] for s in usage_audit['sources']))

# Reconfirm the mechanism boundary and actual accepted raw terminal responses.
cli = [json.loads(l) for l in (B / 'evidences/cli-invocations.jsonl').read_text().splitlines()]
commands = [json.loads(l) for l in (B / 'evidences/commands.jsonl').read_text().splitlines()]
actual_cli = [c for c in commands if c.get('argv') and len(c['argv']) > 1 and c['argv'][1] in ['start','submit']]
assert len(cli) == len(actual_cli) == 10
for i, c in enumerate(cli):
    assert '--no-objective-runtime' in c['argv'] and c['accepted'] and c['response_verified']
    raw = json.load(open(B / c['stdout_path']))
    raw = raw.get('result', raw)
    assert raw['session_id'] == c['session_id']
    if c['command'] == 'submit':
        assert raw['turn']['turn_id'] == messages[i-1]['turn_id']
        assert raw['status'] in ['success','failed']
assert all('--no-objective-runtime' in c['argv'] for c in actual_cli)
assert candidate['completion_interceptions']['coverage'] == 'not_applicable'
assert candidate['completion_interceptions']['events'] == []
result = json.load(open(B / 'result.json'))
assert result['status'] == 'finished_with_errors'
assert all(any(err in s for s in candidate['limitations']) for err in result['errors'])

# The repair must not change business judgments or any existing collection facts.
unchanged = json.loads(json.dumps(candidate))
for i, d in enumerate(unchanged['deliveries']):
    for j, ref in enumerate(d['evidence']):
        if ref['path'] == reference_path:
            d['evidence'][j] = before['deliveries'][i]['evidence'][j]

assert unchanged == before
serialized = json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
output.write_text(serialized)
reloaded = json.load(open(output))
assert reloaded == candidate
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(reloaded)
report = {
    'repair_attempt':2,
    'diagnostic_file':'collection/validation-error.json',
    'repairs':repairs,
    'schema_valid':True,
    'evidence_references_checked':len(refs),
    'unique_evidence_files_checked':len(file_cache),
    'locator_checks':dict(locator_count),
    'tool_associations_checked':tool_ref_count,
    'messages':len(candidate['messages']),
    'deliveries':len(candidate['deliveries']),
    'requirement_checks':len(candidate['requirement_checks']),
    'stage_attempts':len(candidate['stage_attempts']),
    'model_usage_records':len(candidate['model_usage']),
    'checks':['all schema fields and UTC timestamps','all evidence origins, paths, line ranges, JSON fields and event sequences','all message and deadline facts','unique IDs and all stage/tool/wait/requirement references','all source snapshots and preserved copies','all summaries recomputed','all original usage records and deduplication','ablation commands and raw stdout responses','run.status and result.json errors retained','business facts unchanged except seven reference paths and explanatory notes'],
    'output_file':str(output)
}
(V/'repair-2-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
