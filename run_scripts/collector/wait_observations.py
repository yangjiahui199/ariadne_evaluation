"""Prove wait-duration upper bounds from archived native command terminals."""

import hashlib
import json
from pathlib import Path
import re

from run_scripts.collector.tool_events import build_tool_event_index
from run_scripts.evaluator.check_score import instant


def background_bound(tool, events, root, cutoff):
    for reference in tool['observations']:
        event = events.get((reference['path'], reference['line']), {})
        payload = event.get('payload', {})
        if payload.get('type') != 'function_call_output' or payload.get('call_id') != tool['call_id']:
            continue
        match = re.search(r'Command running in background with ID:\s*(\d+)', str(payload.get('output', '')))
        if match is None:
            continue
        relative = Path(reference['path']).with_suffix('.artifacts') / 'background-tasks' / f'shell-{match[1]}.snapshot.json'
        path = Path(root) / relative
        if not path.is_file():
            continue
        snapshot = json.loads(path.read_text())
        if (snapshot.get('version') != 1 or snapshot.get('kind') != 'shell' or str(snapshot.get('task_id')) != match[1]
                or snapshot.get('status') not in {'completed', 'failed', 'interrupted', 'canceled', 'cancelled'}):
            continue
        started, updated = instant(tool['submitted_at']), instant(snapshot.get('updated_at'))
        if None in (started, updated, cutoff) or not started <= updated <= cutoff:
            continue
        return dict(call_id=tool['call_id'], upper_seconds=float(updated - started),
                    terminal_status=snapshot['status'], terminal_recorded_at=snapshot['updated_at'],
                    source_path=str(relative), source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    evidence=[dict(path=reference['path'], locator=f'L{reference["line"]}', origin='run',
                                   note='原始工具返回的后台进程ID'),
                              dict(path=str(relative), locator='$.task_id; $.status; $.updated_at', origin='run',
                                   note='同一原生后台进程已进入终态；状态写入时间只作耗时上界，不冒充精确sleep结束时间')])
    return None


def native_wait_proofs(config, collected, root, external=None):
    root = Path(root)
    if external is not None and not external['business_actions_complete']:
        return {}
    index_path = root / 'evidences/trae/session-index.json'
    tool_path = root / 'collection/tool-events.json'
    if not index_path.is_file() or not tool_path.is_file():
        return {}
    index, tools = (json.loads(path.read_text()) for path in (index_path, tool_path))
    if index['coverage'] != 'complete' or index['missing_session_ids'] or tools['limitations']:
        return {}
    if any(any(not conflict.startswith('conflicting started_at:') and conflict != 'tool times are out of order'
               for conflict in tool['conflicts']) or not tool['observations'] for tool in tools['records']):
        return {}
    raw_input = json.loads((root / 'evidences/collect-input.json').read_text())
    if build_tool_event_index(raw_input, root) != tools:
        raise ValueError('Native command index diverges from original archive: ' + str(root))
    wanted = {}
    for tool in tools['records']:
        if tool['name'] in {'Bash', 'exec_command'} and tool['finished_at'] is None:
            for reference in tool['observations']:
                wanted.setdefault(reference['path'], set()).add(reference['line'])
    events = {}
    for relative, numbers in wanted.items():
        with (root / relative).open() as stream:
            for number, text in enumerate(stream, 1):
                if number in numbers:
                    events[relative, number] = json.loads(text)
    attempts = {item['attempt_id']: item for item in collected['stage_attempts']}
    scopes = {item['delivery_id']: item for item in config['deliveries']}
    threshold = config.get('operational_checks', {}).get('ab_cd_long_sleep', {}).get('max_seconds')
    if threshold is None:
        return {}
    proofs = {}
    for record in collected['deliveries']:
        opened, cutoff = (instant(record[key]) for key in ('window_opened_at', 'cutoff_at'))
        if None in (opened, cutoff):
            continue
        for stage in ('ab', 'cd'):
            if stage not in scopes[record['delivery_id']]['required_stages']:
                continue
            relevant = [item for item in attempts.values() if item['stage'] == stage
                        and item['delivery_id'] == record['delivery_id'] and item['task_id'] is not None]
            if not relevant or any(item['platform_status'] not in {'succeeded', 'failed', 'canceled'}
                                   or instant(item['result_observed_at']) is None
                                   or instant(item['result_observed_at']) > cutoff
                                   or instant(item['submitted_at']) is None for item in relevant):
                continue
            lower = min([opened, *(instant(item['submitted_at']) for item in relevant)])
            bounds, complete = [], True
            for tool in tools['records']:
                if tool['name'] not in {'Bash', 'exec_command'}:
                    continue
                submitted, finished = (instant(tool[key]) for key in ('submitted_at', 'finished_at'))
                if submitted is None:
                    complete = False
                    break
                if not lower <= submitted <= cutoff:
                    continue
                if finished is not None and tool['status'] in {'completed', 'failed', 'canceled', 'cancelled'}:
                    if not submitted <= finished <= cutoff:
                        complete = False
                        break
                    bound = dict(call_id=tool['call_id'], upper_seconds=float(finished - submitted),
                                 terminal_status=tool['status'], terminal_recorded_at=tool['finished_at'],
                                 evidence=[dict(path=item['path'], locator=f'L{item["line"]}', origin='run',
                                                note='原始完整命令进程终态，命令总耗时只作其中任何sleep的上界')
                                           for item in tool['evidence'].get('finished_at', [])])
                else:
                    bound = background_bound(tool, events, root, cutoff)
                if bound is None or bound['upper_seconds'] > threshold:
                    complete = False
                    break
                bound['command'] = tool['command']
                bound['evidence'].extend(dict(path=item['path'], locator=f'L{item["line"]}; call_id={tool["call_id"]}',
                                              origin='run', note='原始命令参数与工具调用ID')
                                         for item in tool['evidence'].get('submitted_at', []))
                bounds.append(bound)
            if complete and bounds:
                proofs[record['delivery_id'] + '/' + stage] = dict(
                    delivery_id=record['delivery_id'], stage=stage, cutoff_at=record['cutoff_at'],
                    threshold_seconds=threshold, max_upper_seconds=max(item['upper_seconds'] for item in bounds),
                    command_count=len(bounds), bounds=bounds,
                    evidence=[dict(path='evidences/trae/session-index.json', locator='$.coverage; $.missing_session_ids',
                                   origin='run', note='全部会话已归档，原始命令索引逐项重新构建一致'),
                              dict(path='collection/tool-events.json', locator='$.records; $.limitations', origin='run',
                                   note='相关区间所有真实shell命令均有截止前原生终态和不超阈值的耗时上界')])
    return proofs
