"""Shared postprocessing modes and ablation evidence checks.

Neither execution runner imports this module or shares execution code with the
other runner. Only collectors and evaluators use the combined mode registry.
"""

import json
from datetime import datetime
from run_scripts.runner.run import FINISHED, RunError, contained, obj, require

EFFECTIVENESS_MODES = {'ariadne_traex', 'traex_skill', 'native_traex', 'code_traex'}
ABLATION_MODES = {'ariadne_full', 'ariadne_no_objective_completion',
                  'ariadne_summary_only_context', 'ariadne_skill_only'}
MODES = EFFECTIVENESS_MODES | ABLATION_MODES
ABLATION_EVIDENCE_FILES = ('ablation.json', 'cli-invocations.jsonl',
                           'runtime-starts.jsonl', 'ariadne-installation.json')
EXECUTION_STATUSES = {'finished': 'finished', 'finished_with_errors': 'finished',
                      'incomplete': 'failed', 'failed': 'failed',
                      'canceled': 'canceled', 'timed_out': 'timed_out'}


def execution_ready(repeat):
    """Find archived executions; callers recheck while holding the run lease."""
    child = repeat/'.child.json'
    if child.exists() or child.is_symlink():
        return False  # Cleanup has not released the archived workspace yet.
    marker = repeat/FINISHED
    if marker.exists() or marker.is_symlink():
        return True  # Preserve legacy discovery; preflight validates the marker.
    paths = [repeat/'result.json', repeat/'evidences/collect-input.json', repeat/'evidences/messages.json']
    if not all(p.is_file() and not p.is_symlink() for p in paths):
        return False
    try:
        result = obj(paths[0])
        return result.get('status') in EXECUTION_STATUSES and bool(result.get('ended_at'))
    except (OSError, ValueError, RunError):
        return False


def execution_manifest(job):
    """Validate the original handoff without rewriting failed execution facts."""
    repeat = job.root
    require(execution_ready(repeat), f'execution is not archived or cleanup is pending: {repeat}')
    path = repeat/'evidences/collect-input.json'
    require(path.is_file() and not path.is_symlink(), f'expected a regular file: {path}')
    manifest = obj(path)
    run = manifest.get('run')
    require(isinstance(run, dict) and all(run.get(k) == v for k, v in job.identity.items()),
            'collect-input run identity does not match the execution')
    marker = repeat/FINISHED
    if marker.exists() or marker.is_symlink():
        require(marker.is_file() and not marker.is_symlink(), f'expected a regular file: {marker}')
        finished = obj(marker)
        require(finished.get('status') in {'finished', 'finished_with_errors'} and
                all(finished.get(k) == v for k, v in job.identity.items()), f'invalid execution marker: {marker}')
        require(run.get('status') == 'finished', 'collect-input run status does not match the execution marker')
    else:
        result = obj(repeat/'result.json')
        require(run.get('status') == EXECUTION_STATUSES[result['status']],
                'collect-input run status does not match the execution result')
        require(run.get('started_at') == result.get('started_at'),
                'collect-input run start does not match the execution result')
        times = [run.get('started_at'), run.get('ended_at'), result.get('ended_at')]
        require(all(isinstance(t, str) and t.endswith('Z') for t in times),
                'archived execution needs actual UTC start and end times')
        start, cutoff, ended = (datetime.fromisoformat(t) for t in times)
        require(start <= cutoff <= ended, 'collect-input run bounds do not match the execution result')
    return manifest


def multi_turn_waiting_enabled(mode, repeat):
    if mode in ABLATION_MODES:
        policy = repeat/'evidences/ablation.json'
    elif mode == 'ariadne_traex':
        policy = repeat/'evidences/dispatch-policy.json'
    else:
        return False
    if not policy.is_file() or policy.is_symlink():
        return False
    installed = obj(policy)
    return installed.get('mode') == mode and installed.get('allow_waiting_for_multi_turn') is True


def cli_response_accepted(row, repeat):
    """Keep an abnormal exit separate from a verified accepted CLI response."""
    code = row.get('exit_code')
    if type(code) is not int:
        return False
    if code in {0, 1}:
        return row.get('accepted') is True
    if code < 0 or row.get('command') != 'submit':
        return False
    # Recheck raw evidence for abnormal exits. Older invocation records marked
    # these responses accepted=false; they remain usable without rewriting logs.
    try:
        path = contained(repeat, row['stdout_path'])
        if not path.is_file() or path.is_symlink():
            return False
        data = obj(path)
        result = data.get('result')
        command = data.get('command', 'submit' if row.get('mode') == 'ariadne_traex' else None)
        if command != 'submit' or not isinstance(result, dict):
            return False
        accepted_statuses = {'success', 'failed', 'canceled'}
        case_path = repeat/'case_snapshot/case.json'
        if (multi_turn_waiting_enabled(row.get('mode'), repeat)
                and case_path.is_file() and not case_path.is_symlink()):
            messages = obj(case_path).get('messages')
            if isinstance(messages, list) and len(messages) > 1:
                accepted_statuses.add('waiting')
        turn = result.get('turn')
        return (isinstance(row.get('session_id'), str) and bool(row['session_id'])
                and result.get('session_id') == row['session_id']
                and result.get('status') in accepted_statuses and result.get('latest_session_status') in accepted_statuses
                and isinstance(turn, dict) and turn.get('session_id') == row['session_id']
                and isinstance(turn.get('turn_id'), str) and bool(turn['turn_id']))
    except (RunError, OSError, ValueError, KeyError, TypeError):
        return False


def waiting_dispatch_boundaries(mode, repeat):
    """Verify dispatch checkpoints from original waiting CLI responses.

    These checkpoints never substitute for actual turn-end timestamps or
    delivery deadlines. Other modes keep their original dispatch contract.
    """
    repeat = contained(repeat, '.')
    if not multi_turn_waiting_enabled(mode, repeat):
        return {}
    case = obj(contained(repeat, 'case_snapshot/case.json'))
    planned = case.get('messages')
    if not isinstance(planned, list) or len(planned) <= 1:
        return {}
    original = json.loads(contained(repeat, 'evidences/messages.json').read_text(encoding='utf-8'))
    require(isinstance(original, list), 'waiting dispatch needs original message records')
    invocations = repeat/'evidences/cli-invocations.jsonl'
    if not invocations.is_file() or invocations.is_symlink():
        return {}
    calls = [json.loads(line) for line in invocations.read_text(encoding='utf-8').splitlines() if line.strip()]
    require(all(isinstance(c, dict) for c in calls), 'waiting dispatch needs structured CLI invocations')
    planned_by_order = {m['order']: m for m in planned}
    boundaries = {}
    for message in original:
        require(isinstance(message, dict), 'waiting dispatch needs structured original messages')
        boundary = message.get('cli_returned_at')
        if message.get('status') != 'waiting' or boundary is None:
            continue
        order = message['message_order']
        require(order in planned_by_order and message.get('turn_ended_at') is None,
                f'message {order}: waiting is not an actual turn ending')
        require(isinstance(boundary, str) and boundary.endswith('Z'),
                f'message {order}: missing actual UTC CLI return time')
        returned = datetime.fromisoformat(boundary)
        known = [message.get(k) for k in ('sent_at', 'received_at', 'responded_at') if message.get(k)]
        require(all(datetime.fromisoformat(t) <= returned for t in known),
                f'message {order}: CLI returned before its recorded activity')
        stdout_path = f'evidences/commands/turn-{order:02d}.stdout'
        matching = [c for c in calls if c.get('command') == 'submit' and c.get('mode') == mode
                    and c.get('stdout_path') == stdout_path]
        require(len(matching) == 1, f'message {order}: waiting dispatch needs one matching CLI invocation')
        call = matching[0]
        require(type(call.get('exit_code')) is int and call['exit_code'] >= 0
                and call.get('response_verified') is True,
                f'message {order}: waiting CLI invocation is not verified')
        path = contained(repeat, stdout_path)
        require(path.is_file() and not path.is_symlink(), f'message {order}: missing original waiting response')
        raw = obj(path)
        require(isinstance(raw, dict) and isinstance(raw.get('result'), dict),
                f'message {order}: invalid original waiting response')
        result = raw['result']
        turn = result.get('turn')
        require(isinstance(turn, dict), f'message {order}: missing original waiting turn')
        sid, tid = message.get('session_id'), message.get('turn_id')
        command = raw.get('command', 'submit' if mode == 'ariadne_traex' else None)
        require(command == 'submit' and isinstance(sid, str) and bool(sid)
                and isinstance(tid, str) and bool(tid) and call.get('session_id') == sid
                and result.get('session_id') == sid and result.get('status') == 'waiting'
                and result.get('latest_session_status') == 'waiting'
                and turn.get('session_id') == sid and turn.get('turn_id') == tid,
                f'message {order}: original response does not prove the waiting checkpoint')
        source = planned_by_order[order]
        text = (contained(repeat/'case_snapshot', source['path']).read_text(encoding='utf-8')
                if source['type'] == 'file' else source['task'])
        argv = call.get('argv')
        require(isinstance(argv, list) and argv and argv[-1] == text,
                f'message {order}: waiting invocation does not match the planned input')
        if call.get('observed_at'):
            require(datetime.fromisoformat(call['observed_at']) <= returned,
                    f'message {order}: CLI return precedes the verified response')
        boundaries[str(order)] = boundary
    return boundaries


def validate_completion_mode(report, repeat):
    """Check accepted CLI flags, with compatibility for archived older runs."""
    if report['run']['mode'] not in ABLATION_MODES:
        return
    interceptions = report.get('completion_interceptions')
    if interceptions is None:
        return
    path = repeat/'evidences/cli-invocations.jsonl'
    direct = path.is_file() and not path.is_symlink()
    if not direct:
        path = repeat/'evidences/runtime-starts.jsonl'
    if not path.is_file() or path.is_symlink():
        return  # Missing proof remains unknown under the case's evidence rules.
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]
    if not rows:
        return
    mode = report['run']['mode']
    if direct:
        require(all(isinstance(row, dict) and row.get('schema_version') == 'ariadne.ablation.cli-invocation.v1'
                    and row.get('mode') == mode and cli_response_accepted(row, repeat)
                    and row.get('command') in {'start', 'submit'}
                    and isinstance(row.get('cli_options'), list) and row['cli_options']
                    and row['cli_options'][0] == row['command'] for row in rows),
                'ablation CLI evidence does not match an accepted start/submit')
        if isinstance(report.get('messages'), list):
            complete = (len(rows) == len(report['messages']) + 1 and rows[0]['command'] == 'start'
                        and all(row['command'] == 'submit' for row in rows[1:])
                        and isinstance(rows[0].get('session_id'), str)
                        and all(row.get('session_id') == rows[0]['session_id'] for row in rows))
            if not complete:
                require(interceptions['coverage'] in {'partial', 'unknown'},
                        'incomplete CLI evidence cannot prove Completion coverage or inapplicability')
                return
        settings = {'--no-objective-runtime' not in row['cli_options'] for row in rows}
    else:
        require(all(isinstance(row, dict) and row.get('schema_version') == 'ariadne.ablation.startup.v1'
                    and row.get('mode') == mode for row in rows), 'ablation startup evidence does not match collected run')
        require(all(type(row.get('objective_runtime_enabled')) is bool for row in rows),
                'invalid Objective/Completion startup evidence')
        settings = {row['objective_runtime_enabled'] for row in rows}
    require(len(settings) == 1, 'inconsistent Objective/Completion startup evidence')
    if settings == {False}:
        require(interceptions['coverage'] == 'not_applicable' and not interceptions['events'],
                'disabled Completion must be not_applicable with no interception events')
    else:
        require(interceptions['coverage'] != 'not_applicable', 'enabled Completion cannot be marked not_applicable')
