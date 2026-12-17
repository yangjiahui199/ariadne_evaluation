"""Collect actual skill calls, delegations and business-action coverage."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import shlex

from run_scripts.collector.facts import evidence_rows, instant
from run_scripts.collector.tool_events import _turn
from run_scripts.runner.run import obj, require


VERSION = 'benchmark.skill-execution.v1'
TRACE_PATH = 'collection/verification/skill-execution.json'


def background_can_submit(command):
    """Recognize the archived one-shot waits/UTC logging without executing them."""
    text = re.sub(r'\$\(date -u \+[A-Za-z0-9%:._-]+\)', 'UTC_TIME', command)
    if ('$(' in text or '`' in text or '<(' in text or '>(' in text or
            re.search(r'<<|[|]|(?<![>&])&(?![&>])|\b(?:eval|for|while|python|sh|bash)\b', text)):
        return True
    try:
        for segment in re.split(r'&&|;', text):
            tokens = shlex.split(segment)
            if not tokens:
                continue
            if tokens[0] == 'sleep' and len(tokens) == 2 and re.fullmatch(r'\d+(?:\.\d+)?', tokens[1]):
                continue
            if tokens[0] == 'cd' and len(tokens) == 2:
                continue
            if tokens[0] in {'echo', 'date'}:
                continue
            if tokens[0] == 'dev_sim' and len(tokens) > 2 and tokens[1] in {'compile', 'deploy', 'test', 'ab', 'cd'} and tokens[2] in {'get', 'metrics', 'logs'}:
                continue
            return True
        return False
    except ValueError:
        return True


def ref(path, line, note):
    return dict(path=path, locator=f'L{line}', origin='run', note=note)


def local_component(attempt):
    if attempt['task_id'] is not None or attempt['stage'] not in {'ci.compile', 'ci.functional_test'}:
        return False
    p = attempt['parameters']
    command = p.get('command', p.get('local_command', ''))
    if not isinstance(command, str):
        return False
    if re.search(r'\bdev_sim\s+(?:compile|test)\s+create\b', command):
        return False
    return bool(p.get('local_only') or p.get('platform_test_submitted') is False or
                p.get('simulated_suite_submitted') is False or re.search(r'\b(?:pytest|go\s+(?:test|build)|make\s+(?:test|build)|compileall)\b', command))


def build_execution(manifest, root):
    root = Path(root).resolve()
    if manifest['run']['mode'] != 'traex_skill' or not manifest.get('sessions'):
        return None
    cutoff = instant(manifest['run']['ended_at'])
    calls, returns, session_info, references, delegations, backgrounds, changes = {}, defaultdict(list), [], [], [], [], []
    artifact_updates, reported_invalidations = [], []
    root_commands = Counter()
    root_tool_names = Counter()
    original_lines = []
    malformed = []
    for source in manifest['sessions']:
        path = root/source['path']
        if path.suffix != '.jsonl':
            continue
        metadata, terminal = None, []
        for line, text in enumerate(path.open(), 1):
            event = json.loads(text)
            payload = event.get('payload', {})
            if event['type'] == 'session_meta':
                metadata = payload
            if metadata is None:
                continue
            if payload.get('type') in {'task_complete', 'task_completed', 'task_interrupted'} and instant(event.get('timestamp')) is not None and instant(event['timestamp']) <= cutoff:
                terminal.append(dict(type=payload['type'], occurred_at=event.get('timestamp'),
                                     evidence=[ref(source['path'], line, '底层会话终态通知，独立于业务通过')]))
            if payload.get('type') not in {'function_call', 'function_call_output'} or instant(event.get('timestamp')) > cutoff:
                continue
            key = (metadata['id'], _turn(payload), payload.get('call_id'))
            if payload['type'] == 'function_call_output':
                returns[key].append(dict(received_at=event['timestamp'], output=payload.get('output'),
                                         evidence=[ref(source['path'], line, '原始工具回执；委派回执不自动证明阶段完成')]))
                continue
            try:
                args = json.loads(payload.get('arguments', '{}'))
            except ValueError:
                malformed.append(f'{source["path"]}:L{line}: malformed tool arguments')
                continue
            item = dict(session_id=metadata['id'], turn_id=key[1], call_id=payload['call_id'], tool=payload['name'],
                        submitted_at=event['timestamp'], arguments=args,
                        evidence=[ref(source['path'], line, '实际工具提交与参数')])
            calls[key] = item
            root_tool_names[(metadata['id'], payload['name'])] += 1
            if payload['name'] == 'Skill':
                references.append(item)
            if payload['name'] == 'Agent':
                delegations.append(item)
            command = args.get('command', args.get('cmd', '')) if isinstance(args, dict) else ''
            if isinstance(command, str) and payload['name'] in {'Bash', 'exec_command'}:
                root_commands[(metadata['id'], command)] += 1
                if '/skills/dev-flow/references/' in command:
                    references.append(item)
            if isinstance(args, dict) and args.get('run_in_background'):
                backgrounds.append(dict(call_id=payload['call_id'], submitted_at=event['timestamp'], command=command,
                                        may_submit_tasks=background_can_submit(command), evidence=item['evidence']))
            if payload['name'] in {'Read', 'Write', 'Edit'} and isinstance(args, dict):
                file_path = args.get('file_path', '')
                if '/skills/dev-flow/references/' in file_path:
                    references.append(item)
                if payload['name'] in {'Write', 'Edit'} and '/workspace/' in file_path and '/artifacts/' not in file_path:
                    changes.append(item)
                if payload['name'] in {'Write', 'Edit'} and '/artifacts/dev-flow/' in file_path:
                    artifact_updates.append(item)
                    try:
                        content = json.loads(args.get('content', ''))
                    except ValueError:
                        content = {}
                    if isinstance(content, dict):
                        for field in ('invalidated_nodes', 'invalidated_stages'):
                            if content.get(field):
                                reported_invalidations.append(dict(call_id=payload['call_id'], submitted_at=event['timestamp'],
                                    field=field, declaration=content[field], evidence=item['evidence'],
                                    note='原始状态声明，候选关联和真实性尚须核验；不凭自填时间或声明自动扣分。'))
        if metadata:
            session_info.append(dict(session_id=metadata['id'], path=source['path'], source=metadata.get('source'),
                                     created_at=metadata.get('timestamp'),
                                     terminal_events=terminal))
    for delegation in delegations:
        delegation['acknowledgments'] = returns[(delegation['session_id'], delegation['turn_id'], delegation['call_id'])]
        children = []
        for session in session_info:
            source = session['source']
            parent = source.get('subagent', {}).get('thread_spawn', {}).get('parent_thread_id') if isinstance(source, dict) else None
            if parent != delegation['session_id']:
                continue
            spawned = source.get('subagent', {}).get('thread_spawn', {})
            created = instant(session['created_at'])
            matched = any(session['session_id'] in str(reply['output']) or (
                spawned.get('agent_path') and spawned['agent_path'] in str(reply['output']) and created is not None and
                instant(delegation['submitted_at']) <= created <= instant(reply['received_at']))
                for reply in delegation['acknowledgments'])
            if matched:
                children.append(session['session_id'])
        delegation['child_session_ids'] = children
        delegation['stage_completion'] = 'unverified'
        delegation['controller_queries'] = [dict(item, responses=returns[(item['session_id'], item['turn_id'], item['call_id'])])
            for item in calls.values() if item['session_id'] == delegation['session_id'] and item['tool'] in {'ListAgents', 'wait'} and
            instant(item['submitted_at']) >= instant(delegation['submitted_at'])]
    for item in artifact_updates:
        item['responses'] = returns[(item['session_id'], item['turn_id'], item['call_id'])]
    index = obj(root/'evidences/trae/session-index.json')
    cli_coverage = []
    messages = {m['message_order']: m for m in json.loads((root/'evidences/messages.json').read_text())}
    for path in sorted((root/'evidences/commands').glob('turn-*.stdout')):
        rows = [json.loads(text) for text in path.read_text().splitlines()]
        roots = [r['thread_id'] for r in rows if r['type'] == 'thread.started']
        command_rows = [r for r in rows if r['type'] == 'item.started' and r.get('item', {}).get('type') == 'command_execution']
        abstract = Counter()
        commands = Counter()
        for item in command_rows:
            command = item['item']['command']
            tool = command.split('(', 1)[0]
            if tool in {'Read', 'Write', 'Edit', 'Grep', 'Glob', 'Skill', 'Agent', 'TaskCreate', 'TaskUpdate', 'TaskList', 'ListAgents', 'WebFetch', 'wait'}:
                abstract[tool] += 1
            else:
                commands[command] += 1
        number = int(path.stem.removeprefix('turn-'))
        message = messages[number]
        opened = instant(message['received_at'] or message['sent_at'])
        ended = instant(message.get('turn_ended_at') or manifest['run']['ended_at'])
        selected = [item for item in calls.values() if item['session_id'] in roots and opened is not None and
                    opened <= instant(item['submitted_at']) <= ended]
        raw = Counter(item['arguments'].get('command', item['arguments'].get('cmd', '')) for item in selected
                      if item['tool'] in {'Bash', 'exec_command'})
        uncovered = dict(commands - raw)
        raw_names = Counter(item['tool'] for item in selected)
        uncovered_tools = dict(abstract - raw_names)
        cli_coverage.append(dict(path=str(path.relative_to(root)), roots=roots,
            terminal_count=sum(r['type'] in {'turn.completed', 'turn.failed'} for r in rows),
            command_count=sum(commands.values()), uncovered_commands=uncovered, uncovered_tools=uncovered_tools,
            evidence=[dict(path=str(path.relative_to(root)), locator=f'L1-L{len(rows)}', origin='run',
                           note='CLI 原始完整流，用于交叉核验 rollout 保存错误期间的实际命令和终态')]))
    tools = obj(root/'collection/tool-events.json')
    matched = all(not row['uncovered_commands'] and not row['uncovered_tools'] and row['terminal_count'] == 1 for row in cli_coverage)
    complete = (index['coverage'] == 'complete' and not index['missing_session_ids'] and not malformed and
                not tools['limitations'] and all(t['observations'] for t in tools['records']) and matched and bool(cli_coverage))
    complete = complete and not any(b['may_submit_tasks'] for b in backgrounds)
    return dict(version=VERSION, kind='skill', run_id=manifest['run']['run_id'], nodes=[], invalidations=[],
                business_actions_complete=complete, session_info=session_info, reference_calls=references,
                delegations=delegations, background_actions=backgrounds, candidate_changes=changes,
                artifact_updates=artifact_updates, reported_invalidations=reported_invalidations,
                cli_coverage=cli_coverage, limitations=malformed,
                note='参考文档读取和 TODO 只记录为导航/意图，不自动充当阶段进入或业务通过。委派提交、回执、子会话终态分别保留。')


def load_execution(collected, root, *, verify_raw=False):
    if collected['run']['mode'] != 'traex_skill' or not any(e['path'] == TRACE_PATH for e in evidence_rows(collected)):
        return None
    root = Path(root).resolve()
    value = obj(root/TRACE_PATH)
    require(value['version'] == VERSION and value['run_id'] == collected['run']['run_id'], 'skill execution identity mismatch')
    if verify_raw:
        require(value == build_execution(obj(root/'evidences/collect-input.json'), root), 'skill execution differs from raw evidence')
    return value
