"""Archive the outer Ariadne timeline separately from business task attempts.

No node completion or router assertion is promoted to business success. The
scorer checks the existing business prerequisites at each actual selection.
"""

from collections import defaultdict
import json
from pathlib import Path
import re
import shlex

from run_scripts.collector.facts import evidence_rows
from run_scripts.collector.tool_events import _instant as instant
from run_scripts.runner.run import obj, require


VERSION = 'benchmark.ariadne-execution.v1'
TRACE_PATH = 'collection/verification/ariadne-execution.json'
NODE_STAGES = {
    'dev_flow/prepare': ['prepare'],
    'dev_flow/requirement_plan': ['requirement_analysis'],
    'dev_flow/implement': ['implementation'],
    'dev_flow/ci_test': ['ci.rule_check', 'ci.unit_test', 'ci.compile', 'ci.deploy', 'ci.functional_test'],
    'dev_flow/ab_validate': ['ab'], 'dev_flow/cd_release': ['cd'],
}
NODE_STAGES.update({ref.replace('dev_flow/', 'dev_flow_ablation/'): list(stages)
                    for ref, stages in list(NODE_STAGES.items())})


def reference(path, locator, note):
    return dict(path=str(path), locator=locator, origin='run', note=note)


def background_can_submit(command):
    """Prove a narrow class of read-only background monitors cannot submit tasks."""
    if re.fullmatch(r'\s*sleep\s+\d+(?:\.\d+)?\s*', command):
        return False
    # Only permit the observed cd/sleep/metrics/echo/date monitor grammar.
    # Unknown scripts, command substitution or shell control remain unknown.
    text = re.sub(r'\$\(date -u \+%Y-%m-%dT%H:%M:%SZ\)', 'DATE', command)
    if '$(' in text or '`' in text or '<(' in text or '>(' in text or re.search(r'<<|[|]|(?<![>&])&(?![&>])|\b(?:eval|for|while|python|sh|bash)\b', text):
        return True
    try:
        segments = re.split(r'&&|;', text)
        for segment in segments:
            tokens = shlex.split(segment)
            if not tokens:
                continue
            if tokens[0] == 'cd' and len(tokens) == 2:
                continue
            if tokens[0] == 'sleep' and len(tokens) == 2 and re.fullmatch(r'\d+(?:\.\d+)?', tokens[1]):
                continue
            if tokens[0] in {'echo', 'date'}:
                continue
            if (tokens[0] == 'dev_sim' and len(tokens) > 2 and tokens[1] in {'compile', 'deploy', 'test', 'ab', 'cd'}
                    and tokens[2] in {'get', 'metrics', 'logs'}):
                continue
            return True
        return False
    except ValueError:
        return True


def build_execution(manifest, root):
    root = Path(root).resolve()
    sessions = sorted((root/'evidences/ariadne/sessions').glob('*/session.json'))
    if not sessions:
        return None
    require(len(sessions) == 1, 'outer execution needs a unique archived Ariadne session')
    session_root = sessions[0].parent
    session = obj(sessions[0])
    log = session_root/'events.jsonl'
    events = [json.loads(line) for line in log.read_text().splitlines()]
    seqs = [e['seq'] for e in events]
    contiguous = bool(events) and seqs == list(range(1, seqs[-1]+1))
    limit = instant(manifest['run']['ended_at'])
    relative = str(log.relative_to(root))
    case = obj(root/'case_snapshot/case.json')
    config = obj(root/'case_snapshot/evaluation/scoring.json')
    planned = {m['order']: m for m in case['messages']}
    turn_orders = {}
    for line in (session_root/'turns.jsonl').read_text().splitlines():
        turn = json.loads(line)
        row = planned.get(turn['seq'])
        if row is None:
            continue
        text = ((root/'case_snapshot'/row['path']).read_text() if row['type'] == 'file' else row.get('task'))
        if turn['text'] == text:
            turn_orders[turn['turn_id']] = turn['seq']
    routes, nodes, invalidations, limitations = [], [], [], []
    current_turn, last_route = None, None
    completions = {e['step_id']: (i, e) for i, e in enumerate(events, 1)
                   if e['type'] in {'step.completed', 'step.failed'}}
    batch_ends = {e['batch_id']: (i, e) for i, e in enumerate(events, 1)
                  if e['type'] in {'batch.completed', 'batch.failed'}}
    for line, event in enumerate(events, 1):
        if instant(event['created_at']) > limit:
            continue
        if event['type'] == 'turn.received':
            current_turn = event.get('turn_id')
        if event['type'] == 'routing.decided':
            decision = event['decision']
            last_route = dict(event_seq=event['seq'], router_ref=event['router_ref'], turn_id=event['trigger'].get('turn_id'),
                              message_order=turn_orders.get(event['trigger'].get('turn_id')),
                              selected_at=event['created_at'], trigger=event['trigger'], action=decision['action'],
                              selected_nodes=[i.get('node_ref') for i in decision.get('items', [])],
                              reason=decision.get('reason'), kind=decision.get('kind'),
                              evidence=[reference(relative, f'L{line}; seq={event["seq"]}', '实际外部路由决策及所选择节点')])
            for call in event.get('ai_call_refs', []):
                for key in ('prompt_path', 'response_path', 'call_path'):
                    if call.get(key) and (session_root/call[key]).is_file():
                        path = (session_root/call[key]).relative_to(root)
                        last_route['evidence'].append(reference(path, '$' if path.suffix == '.json' else 'entire file',
                                                                  '本次 router 实际输入、决策响应或调用记录；不作为业务通过证明'))
            routes.append(last_route)
        if event['type'] != 'node_execution.pending_created':
            continue
        sid = event['step_id']
        step_path = session_root/'steps'/(sid+'.json')
        if not step_path.is_file():
            limitations.append(f'{relative}:L{line}: missing step {sid}')
            continue
        step = obj(step_path)
        order = turn_orders.get(current_turn)
        deliveries = [d['delivery_id'] for d in config['deliveries'] if order in d['message_orders']]
        row = dict(step_id=sid, node_ref=event['node_ref'], router_ref=step.get('router_ref'),
                   execution_state_id=event['execution_state_id'], batch_id=event.get('payload', {}).get('batch_id'),
                   turn_id=current_turn, message_order=order, delivery_id=deliveries[0] if len(deliveries) == 1 else None,
                   route_event_seq=last_route['event_seq'] if last_route else None,
                   selected_at=last_route['selected_at'] if last_route else None,
                   submitted_at=event['created_at'], started_at=None, runtime_finished_at=None,
                   result_available_at=None, runtime_status=step['status'],
                   reported_business_status=step.get('output', {}).get('conclusion'),
                   reported_gate=step.get('output', {}).get('gate'),
                   source_snapshot=step.get('output', {}).get('source_snapshot'),
                   artifact_id=step.get('output', {}).get('artifact_ref'),
                   task_ids=[step['output']['task_id']] if step.get('output', {}).get('task_id') else [],
                   attempts=[], evidence=[reference(relative, f'L{line}; seq={event["seq"]}', '实际外部节点提交'),
                       reference(step_path.relative_to(root), '$.output', '归档节点自报业务输出；须与原始业务事实交叉核验')])
        if sid in completions:
            i, end = completions[sid]
            row['runtime_finished_at'] = end['created_at']
            row['evidence'].append(reference(relative, f'L{i}; seq={end["seq"]}', 'Runtime 节点终态事件，独立于业务成功'))
        if row['batch_id'] in batch_ends:
            i, end = batch_ends[row['batch_id']]
            row['result_available_at'] = end['created_at']
            row['evidence'].append(reference(relative, f'L{i}; seq={end["seq"]}', '外部执行方汇聚到本节点结果'))
        for aid in step['attempt_ids']:
            path = session_root/'attempts'/aid/'handler/agent.default/artifacts/execution_manifest.json'
            if path.is_file():
                m = obj(path)
                row['attempts'].append(dict(attempt_id=aid, session_id=m.get('session_id'), started_at=m.get('started_at'),
                                            finished_at=m.get('ended_at'), runtime_status=m.get('status'),
                                            evidence=[reference(path.relative_to(root), '$', '节点底层实际调用及会话关联')]))
        starts = [a['started_at'] for a in row['attempts'] if a['started_at']]
        row['started_at'] = min(starts) if starts else None
        affected = step.get('output', {}).get('invalidated_nodes', [])
        if affected:
            invalidations.append(dict(step_id=sid, occurred_at=row['result_available_at'] or row['runtime_finished_at'],
                                      node_refs=affected, stages=sorted({stage for node in affected for stage in NODE_STAGES.get(node, [])}),
                                      evidence=[reference(step_path.relative_to(root), '$.output.invalidated_nodes', '实际归档的下游失效声明')]))
        nodes.append(row)
    background = []
    for source in manifest['sessions']:
        path = root/source['path']
        if path.suffix != '.jsonl':
            continue
        for line, text in enumerate(path.open(), 1):
            if 'run_in_background' not in text:
                continue
            event = json.loads(text)
            payload = event.get('payload', {})
            if payload.get('type') != 'function_call' or instant(event['timestamp']) > limit:
                continue
            try:
                args = json.loads(payload['arguments'])
            except (ValueError, KeyError):
                continue
            if args.get('run_in_background'):
                command = args.get('command', args.get('cmd', ''))
                background.append(dict(call_id=payload['call_id'], submitted_at=event['timestamp'], command=command,
                                       may_submit_tasks=background_can_submit(command),
                                       evidence=[reference(source['path'], f'L{line}; call_id={payload["call_id"]}',
                                                           '实际后台动作；是否可能隐藏业务提交与其等待时长分别判断')]))
    index_path = root/'evidences/trae/session-index.json'
    index = obj(index_path) if index_path.exists() else {}
    tool_path = root/'collection/tool-events.json'
    tools = obj(tool_path) if tool_path.is_file() else {}
    raw_complete = (contiguous and index.get('coverage') == 'complete' and not index.get('missing_session_ids') and
                    bool(tools.get('records')) and not tools.get('limitations') and
                    all(t['observations'] for t in tools['records']) and not limitations)
    from run_scripts.collector.run_support import waiting_dispatch_boundaries
    waiting_boundaries = waiting_dispatch_boundaries(manifest['run']['mode'], root)
    return dict(version=VERSION, run_id=manifest['run']['run_id'], session_id=session['session_id'],
                **({'waiting_dispatch_boundaries': waiting_boundaries} if waiting_boundaries else {}),
                root_coverage='complete' if contiguous else 'partial', business_actions_complete=raw_complete and
                not any(b['may_submit_tasks'] for b in background), routes=routes, nodes=nodes,
                invalidations=invalidations, background_actions=background, limitations=limitations,
                evidence=[reference(relative, f'L1-L{len(events)}; seq=1..{seqs[-1] if seqs else 0}', '原始外部事件全序列'),
                          reference(index_path.relative_to(root), '$', '运行器根及子会话归档覆盖')])


def load_execution(collected, root, *, verify_raw=False):
    root = Path(root).resolve()
    path = root/TRACE_PATH
    referenced = any(e['path'] == TRACE_PATH for e in evidence_rows(collected))
    if not referenced:
        return None
    require(path.is_file() and not path.is_symlink(), 'missing outer Ariadne execution evidence')
    value = obj(path)
    require(value.get('version') == VERSION and value['run_id'] == collected['run']['run_id'], 'outer execution identity mismatch')
    if verify_raw:
        require(value == build_execution(obj(root/'evidences/collect-input.json'), root), 'outer execution diverges from raw archive')
    return value
