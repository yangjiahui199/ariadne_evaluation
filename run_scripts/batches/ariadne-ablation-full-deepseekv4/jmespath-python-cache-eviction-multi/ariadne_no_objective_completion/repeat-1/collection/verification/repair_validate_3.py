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
nav = json.load(open(V / 'navigation.json'))
lookup = {(r['session_id'], r['turn_id'], r['call_id']): r for r in index}

def ref_for(i, scope):
    r = index[i]
    return {'session_id':r['session_id'], 'turn_id':r['turn_id'], 'call_id':r['call_id'], 'scope':scope}

def raw_evidence(i, note):
    r = index[i]
    result = []
    used = set()
    for key, values in r['evidence'].items():
        for val in values:
            pair = (val['path'],val['line'])
            if pair in used:
                continue
            used.add(pair)
            result.append({'path':val['path'], 'locator':'L'+str(val['line']), 'origin':'run', 'note':note+': '+key+'; session='+r['session_id']+', turn='+r['turn_id']+', call='+r['call_id']})
    return result

old_prepare = next(a for a in candidate['stage_attempts'] if a['attempt_id']=='t2-prepare')
prepare_specs = [(13,'t2-prepare-cli-probe','passed','snapshot 探测返回 algorithm=sha256、entry_count=0 且自身 EXIT=0，确认工具支持快照'),(14,'t2-prepare-skill-status-before','failed','三处安装状态均为 missing；查询命令退出 0 不代表安装就绪，保留安装前检查不通过'),(15,'t2-prepare-skill-install','passed','实际 install --agent all 响应三处 status=installed，且自身 EXIT=0'),(16,'t2-prepare-skill-status-after','passed','实际复验三处 state=current，列出相应 Skill 与参考文件'),(19,'t2-prepare-records','passed','实际写入准备报告并解析 installation.json，结果 conclusion=succeeded；安装业务结果由前面独立安装及复验响应支持'),(20,'t2-prepare','passed','逐份解析五个准备 JSON 均打印 OK，无 BAD；此前快照探测及安装、复验均已观察到，准备业务结果成立')]
new_prepare = []
for i, ident, status, reason in prepare_specs:
    r = index[i]
    assert r['name']=='Bash'
    cmd_interval = {k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}
    a = {'delivery_id':'primary-contract','message_order':2,'stage':'prepare','attempt_id':ident,'source_snapshot':None,'artifact_id':None,'deployment_id':None,'task_id':None,'status':status,'platform_status':None,**cmd_interval,'parameters':{'tool_event_ref':ref_for(i,'command_container' if i in [15,16,19,20] else 'stage_command'),'command':r['command'],'command_interval':cmd_interval,'setup_action':ident,'command_exit_code':r['exit_code'],'business_output':nav[i]['output']},'reason':reason+'。这是实际准备命令的执行区间，不用整个 prepare 节点或多条命令的外层时长替代；不绑定尚未实现的业务源码快照。','evidence':raw_evidence(i,reason)}
    if i==13:
        a['parameters']['supporting_navigation_actions']=[{'tool_event_ref':ref_for(j,'command_container'),'command_interval':{k:index[j][k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'evidence':raw_evidence(j,'同轮工具/目录/参考资料定位动作')} for j in [6,7,8,9,10,11,12,17,18]]
    if i==20:
        a['parameters']['verified_prepare_attempts']=[x[1] for x in prepare_specs if x[0] in [13,15,16,19]]
        a['evidence']+=old_prepare['evidence']
    new_prepare.append(a)
# Verify command business output, not only the shell container status.
assert '"entry_count":0' in nav[13]['output'] and 'EXIT=0' in nav[13]['output']
assert nav[14]['output'].count('"state":"missing"')==3
assert nav[15]['output'].count('"status":"installed"')==3
assert nav[16]['output'].count('"state":"current"')==3
assert 'installation OK: succeeded' in nav[19]['output']
assert nav[20]['output'].count('OK  artifacts/dev-flow/prepare/')==5 and 'BAD' not in nav[20]['output']
pos = candidate['stage_attempts'].index(old_prepare)
candidate['stage_attempts'][pos:pos+1] = new_prepare
repairs.append({'attempt_id':'t2-prepare','change':'replace grouped action_sequence with six original setup commands, preserve pre-install missing state and four distinct times per command','new_attempt_ids':[a['attempt_id'] for a in new_prepare]})
primary = next(d for d in candidate['deliveries'] if d['delivery_id']=='primary-contract')
pos = next(i for i,r in enumerate(primary['stage_refs']) if r['attempt_id']=='t2-prepare')
primary['stage_refs'][pos:pos+1] = [{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in new_prepare]

old_ab = next(a for a in candidate['stage_attempts'] if a['attempt_id']=='t9-ab-preparation')
baseline = next(a for a in candidate['stage_attempts'] if a['stage']=='ab.baseline_compile')
# There was an AB node, but no submitted AB experiment. All its actual
# preparatory actions belong to the already-recorded baseline build.
steps = []
for ref in old_ab['parameters']['action_refs']:
    r=lookup[(ref['session_id'],ref['turn_id'],ref['call_id'])]
    steps.append({'tool_event_ref':{**ref,'scope':'command_container'},'command':r['command'],'command_interval':{k:r[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']}})
baseline['parameters']['ab_node_preparation']={'node_ref':'dev_flow_ablation/ab_validate','runtime_node_conclusion':'failed','experiment_submitted':False,'actions':steps,'evidence':old_ab['evidence'],'reason':'实际 AB 节点核验 CI、原版提取和基线构建；缺少基线工件，未创建 AB 实验，节点失败不清除已执行的基线任务事实。'}
baseline['evidence']+=old_ab['evidence']
candidate['stage_attempts'].remove(old_ab)
final = next(d for d in candidate['deliveries'] if d['delivery_id']=='final-release')
final['stage_refs']=[r for r in final['stage_refs'] if r['attempt_id']!='t9-ab-preparation']
repairs.append({'attempt_id':'t9-ab-preparation','change':'no AB experiment submitted; preserve node preparation and failure inside actual ab.baseline_compile parameters and evidence, remove synthetic AB stage attempt'})
candidate['limitations'].append('第三次修正核验：prepare 按实际 snapshot 探测、安装前 missing、skill install、安装后 current、报告写入、JSON 校验六条命令保留精确区间；scope 不再使用 action_sequence。AB 节点只执行基线构建准备，未提交实验；其实际动作和失败终态保存在 ab.baseline_compile.parameters.ab_node_preparation 及最终交付的原始节点证据，不新造 AB 平台或业务实验尝试。')

def elapsed_for(a):
    if a['started_at'] and a['finished_at']:
        t1=datetime.fromisoformat(a['started_at'].replace('Z','+00:00'))
        t2=datetime.fromisoformat(a['finished_at'].replace('Z','+00:00'))
        return round((t2-t1).total_seconds(),6)
    return None
candidate['summary']['stage_attempt_elapsed_seconds']=[{'attempt_id':a['attempt_id'],'seconds':elapsed_for(a)} for a in candidate['stage_attempts']]
refs.clear()
walk(candidate)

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

# Only supported setup decomposition and unsubmitted AB-stage classification
# may change; all requirements, messages, delivery boundaries and platform facts stay.
for key in ['schema_version','run','messages','requirement_checks','model_usage','completion_interceptions','ab_cd_wait_traces']:
    assert candidate[key] == before[key], key
for d, old in zip(candidate['deliveries'],before['deliveries']):
    assert {k:v for k,v in d.items() if k!='stage_refs'}=={k:v for k,v in old.items() if k!='stage_refs'}
for k,v in candidate['summary'].items():
    if k!='stage_attempt_elapsed_seconds':
        assert v==before['summary'][k]
old_attempts={a['attempt_id']:a for a in before['stage_attempts']}
for a in candidate['stage_attempts']:
    if a['attempt_id'] not in {x['attempt_id'] for x in new_prepare} and a['stage']!='ab.baseline_compile':
        assert a==old_attempts[a['attempt_id']],a['attempt_id']
for k in ['task_id','status','platform_status','submitted_at','started_at','finished_at','result_observed_at','source_snapshot','artifact_id']:
    assert baseline[k]==old_attempts[baseline['attempt_id']][k]
assert len(candidate['stage_attempts'])==len(before['stage_attempts'])+4
assert candidate['limitations'][:-1]==before['limitations']

# Every command stage uses its real command timing; only analysis,
# implementation and rule review may use a relevant action sequence.
scope_audit=[]
allowed_sequences={'requirement_analysis','implementation','ci.rule_check'}
for a in candidate['stage_attempts']:
    ref=a['parameters'].get('tool_event_ref')
    if not ref:
        continue
    r=by_tool[(ref['session_id'],ref['turn_id'],ref['call_id'])]
    if ref['scope']=='action_sequence':
        assert a['stage'] in allowed_sequences,(a['attempt_id'],'command stage cannot use action_sequence')
        actions=a['parameters']['action_refs']
        first=by_tool[(actions[0]['session_id'],actions[0]['turn_id'],actions[0]['call_id'])]
        last=by_tool[(actions[-1]['session_id'],actions[-1]['turn_id'],actions[-1]['call_id'])]
        assert a['submitted_at']==first['submitted_at']
        assert a['started_at']==first['started_at']
        assert a['finished_at']==last['finished_at']
        assert a['result_observed_at']==last['result_observed_at']
    elif ref['scope']=='stage_command':
        for k in ['submitted_at','started_at','finished_at','result_observed_at']:
            assert a[k]==r[k],(a['attempt_id'],k)
    else:
        assert a['submitted_at']==r['submitted_at']
        for k in ['started_at','finished_at','result_observed_at']:
            assert a[k] is None or a[k]==r[k],(a['attempt_id'],k)
        if a['started_at'] is None or a['finished_at'] is None:
            assert 'command_interval' in a['parameters'],a['attempt_id']
    scope_audit.append({'attempt_id':a['attempt_id'],'stage':a['stage'],'scope':ref['scope'],'times_valid':True})
# Check raw CommandExecution timestamps directly for each new setup attempt.
for i,ident,status,reason in prepare_specs:
    r=index[i]
    sub=r['evidence']['submitted_at'][0]
    p=(B/sub['path']).resolve()
    event=json.loads(file_cache[p][sub['line']-1])
    assert event['payload']['type']=='function_call' and event['payload']['call_id']==r['call_id']
    assert event['timestamp']==r['submitted_at']
    for key,msfield in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
        matches=[]
        for ev in r['evidence'][key]:
            pd=json.loads(file_cache[(B/ev['path']).resolve()][ev['line']-1])['payload']
            if pd.get('type')=='item_completed' and pd.get('item',{}).get('id')==r['call_id'] and msfield in pd:
                matches.append(datetime.fromtimestamp(pd[msfield]/1000, __import__('datetime').timezone.utc))
        assert dt(r[key]) in matches,(ident,key)
    ob=r['evidence']['result_observed_at'][0]
    event=json.loads(file_cache[(B/ob['path']).resolve()][ob['line']-1])
    assert event['payload']['type']=='function_call_output' and event['payload']['call_id']==r['call_id']
    assert event['timestamp']==r['result_observed_at']

serialized = json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
output.write_text(serialized)
reloaded = json.load(open(output))
assert reloaded == candidate
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(reloaded)
report = {
    'repair_attempt':3,
    'diagnostic_file':'collection/validation-error.json',
    'repairs':repairs,
    'schema_valid':True,
    'stage_scope_audit':scope_audit,
    'evidence_references_checked':len(refs),
    'unique_evidence_files_checked':len(file_cache),
    'locator_checks':dict(locator_count),
    'tool_associations_checked':tool_ref_count,
    'messages':len(candidate['messages']),
    'deliveries':len(candidate['deliveries']),
    'requirement_checks':len(candidate['requirement_checks']),
    'stage_attempts':len(candidate['stage_attempts']),
    'model_usage_records':len(candidate['model_usage']),
    'checks':['all schema fields and UTC timestamps','all evidence origins, paths, line ranges, JSON fields and event sequences','all message and deadline facts','unique IDs and all stage/tool/wait/requirement references','all source snapshots and preserved copies','all summaries recomputed','all original usage records and deduplication','ablation commands and raw stdout responses','run.status and result.json errors retained','all command-stage scope and four timing fields verified; original setup commands preserved; no AB experiment invented'],
    'output_file':str(output)
}
(V/'repair-3-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False))
