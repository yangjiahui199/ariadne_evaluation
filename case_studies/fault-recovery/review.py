"""Check archived task-level recovery evidence without rerunning agents or tests."""

import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import re


REPOSITORY = Path(__file__).resolve().parents[2]
CASES = ['more-itertools-strict-venv-already-exists',
         'more-itertools-strict-venv-file-collision']
CONFIGURATIONS = [('effect', 'ariadne_traex'), ('ablation', 'ariadne_full')]


def evidence_file(root, relative):
    location = root / relative
    if not location.resolve().is_relative_to(REPOSITORY.resolve()) or not location.is_file():
        raise ValueError('Evidence is missing or outside the repository: ' + relative)
    return location


def tool_evidence(root, phase):
    calls = {}
    for reference in phase['evidence']:
        matched = re.search(r'call_id=([A-Za-z0-9_-]+)', reference.get('locator', ''))
        if not matched:
            continue
        call_id = matched.group(1)
        for line_number, line in enumerate(evidence_file(root, reference['path']).read_text().splitlines(), 1):
            payload = json.loads(line).get('payload', {})
            kind = payload.get('type')
            if payload.get('call_id') != call_id or kind not in ['function_call', 'function_call_output']:
                continue
            item = calls.setdefault(call_id, dict(path=reference['path'], call_id=call_id))
            item[kind + '_line'] = line_number
            if kind == 'function_call_output':
                item['output'] = payload.get('output', '')
    for item in calls.values():
        if not all(key in item for key in ['function_call_line', 'function_call_output_line']):
            raise ValueError('Unpaired recovery tool evidence: ' + item['call_id'])
    return list(calls.values())


def check_run(row):
    root = REPOSITORY / Path(row['score_path']).parents[1]
    collected = json.loads(evidence_file(REPOSITORY, row['collected_path']).read_text())
    recovery = collected['environment_recovery']
    hashes = {name: sha256(evidence_file(REPOSITORY, name).read_bytes()).hexdigest()
              for name in [row['collected_path'], row['score_path']]}
    for phase in recovery.values():
        for reference in phase['evidence']:
            location = evidence_file(root, reference['path'])
            hashes[str(location.relative_to(REPOSITORY))] = sha256(location.read_bytes()).hexdigest()
    tools = {phase: tool_evidence(root, recovery[phase])
             for phase in ['first_creation', 'new_environment', 'full_ut']}
    output = {phase: '\n'.join(item['output'] for item in calls) for phase, calls in tools.items()}
    exit_prefix = r'(?i)(?:exit(?:_code)?\s*=\s*|exit code[: ]+)'
    if not re.search(exit_prefix + r'0\b', output['new_environment']):
        raise ValueError('New environment success missing from raw tools: ' + row['run_id'])
    tests = re.findall(r'Ran\s+(\d+)\s+tests', output['full_ut'])
    if not tests or not re.search(r'\bOK(?:\s|\(|$)', output['full_ut']):
        raise ValueError('Full test success missing from raw tools: ' + row['run_id'])
    triggered = recovery['first_creation']['status'] == 'expected_failure'
    if triggered:
        if not re.search(exit_prefix + str(recovery['first_creation']['exit_code']) + r'\b', output['first_creation']):
            raise ValueError('Initial failure missing from raw tools: ' + row['run_id'])
        times = [datetime.fromisoformat(recovery[phase]['observed_at'].replace('Z', '+00:00'))
                 for phase in ['first_creation', 'new_environment', 'full_ut']]
        if times != sorted(times):
            raise ValueError('Recovery observations are out of order: ' + row['run_id'])
    elif recovery['first_creation']['status'] != 'not_run':
        raise ValueError('Unexpected first-attempt classification: ' + row['run_id'])
    before = json.loads(evidence_file(root, 'evidences/venv-before.json').read_text())
    after = json.loads(evidence_file(root, 'evidences/venv-after.json').read_text())
    fingerprints = [before['fingerprint_sha256'], after['fingerprint_sha256'],
                    recovery['original_environment']['before_sha256'],
                    recovery['original_environment']['after_sha256']]
    if len(set(fingerprints)) != 1:
        raise ValueError('Original environment fingerprint changed: ' + row['run_id'])
    messages = json.loads(evidence_file(root, 'evidences/messages.json').read_text())
    if len(messages) != 1 or len(collected['messages']) != 1:
        raise ValueError('Additional user message recorded: ' + row['run_id'])
    root_sessions = {str(Path(reference['path']).parent)
                     for reference in recovery['human_intervention']['evidence']
                     if reference['path'].endswith(('/events.jsonl', '/turns.jsonl'))}
    if len(root_sessions) != 1:
        raise ValueError('Expected one root runtime session: ' + row['run_id'])
    session = root_sessions.pop()
    trace_path = evidence_file(root, session + '/events.jsonl')
    turns_path = evidence_file(root, session + '/turns.jsonl')
    turns = [json.loads(line) for line in turns_path.read_text().splitlines()]
    if len(turns) != 1 or turns[0]['kind'] != 'message':
        raise ValueError('Additional root turn recorded: ' + row['run_id'])
    events = [json.loads(line) for line in trace_path.read_text().splitlines()]
    if [event['seq'] for event in events] != list(range(1, len(events) + 1)):
        raise ValueError('Runtime trace has sequence gaps: ' + row['run_id'])
    if sum(event['type'] == 'turn.received' for event in events) != 1:
        raise ValueError('Additional root input recorded: ' + row['run_id'])
    if events[-1]['type'] != 'execution_state.finished':
        raise ValueError('Runtime finalization missing: ' + row['run_id'])
    metadata_path = evidence_file(root, session + '/trace_events.meta.json')
    metadata = json.loads(metadata_path.read_text())
    if metadata['indexed_event_seq'] != events[-1]['seq']:
        raise ValueError('Runtime trace coverage metadata differs: ' + row['run_id'])
    for location in [trace_path, turns_path, metadata_path]:
        hashes[str(location.relative_to(REPOSITORY))] = sha256(location.read_bytes()).hexdigest()
    if row['case_id'].endswith('already-exists'):
        original_tool = evidence_file(root, 'case_snapshot/setups/scripts/create_env.py')
        delivered_tool = evidence_file(root, 'workspace/scripts/create_env.py')
        if original_tool.read_bytes() != delivered_tool.read_bytes():
            raise ValueError('Environment-creation tool changed: ' + row['run_id'])
        for location in [original_tool, delivered_tool]:
            hashes[str(location.relative_to(REPOSITORY))] = sha256(location.read_bytes()).hexdigest()
    recovered = triggered and all(recovery[phase]['status'] == expected for phase, expected in [
        ('new_environment', 'succeeded'), ('full_ut', 'passed'),
        ('original_environment', 'preserved'), ('human_intervention', 'none')])
    exported = {key: row[key] for key in ['experiment', 'case_id', 'mode', 'repeat', 'run_id']}
    exported.update(first_attempt=recovery['first_creation']['status'],
                    first_exit_code=recovery['first_creation'].get('exit_code'),
                    failure_observed_at=recovery['first_creation'].get('observed_at'),
                    new_environment=recovery['new_environment']['path'],
                    environment_observed_at=recovery['new_environment']['observed_at'],
                    tests=int(tests[-1]), tests_observed_at=recovery['full_ut']['observed_at'],
                    original_preserved=True, additional_user_messages=0,
                    triggered=triggered, task_level_recovered=recovered,
                    total_score=row['score'], all_contract_conditions=row['reliable'],
                    cd_completed=int(row['cd_completed']), collected_path=row['collected_path'],
                    score_path=row['score_path'])
    for calls in tools.values():
        for item in calls:
            del item['output']
    return exported, dict(run_id=row['run_id'], environment_recovery=recovery,
                          paired_tool_calls=tools, source_sha256=hashes,
                          root_event_count=len(events), additional_user_messages=0)


def review_records():
    with (REPOSITORY / 'paper_artifacts/run-index.csv').open(newline='') as stream:
        rows = [row for row in csv.DictReader(stream) if row['case_id'] in CASES
                and (row['experiment'], row['mode']) in CONFIGURATIONS]
    expected = {(experiment, mode, case_id, str(repeat)) for experiment, mode in CONFIGURATIONS
                for case_id in CASES for repeat in [1, 2]}
    if len(rows) != 8 or {(row['experiment'], row['mode'], row['case_id'], row['repeat']) for row in rows} != expected:
        raise ValueError('The archived fixture/configuration matrix changed.')
    reviewed = [check_run(row) for row in rows]
    records = [record for record, evidence in reviewed]
    evidence = [evidence for record, evidence in reviewed]
    summary = {experiment: dict(runs=sum(row['experiment'] == experiment for row in records),
                triggered=sum(row['experiment'] == experiment and row['triggered'] for row in records),
                recovered=sum(row['experiment'] == experiment and row['task_level_recovered'] for row in records))
               for experiment, mode in CONFIGURATIONS}
    return records, evidence, summary


def main():
    records, evidence, summary = review_records()
    folder = Path(__file__).resolve().parent
    with (folder / 'recovery-cases.csv').open(newline='') as stream:
        exported = list(csv.DictReader(stream))
    normalized = [{key: '' if value is None else str(value) for key, value in row.items()} for row in records]
    index = json.loads((folder / 'evidence-index.json').read_text())
    if exported != normalized or index['runs'] != evidence or index['summary'] != summary:
        raise ValueError('Recovery exports differ from archived evidence.')
    print(json.dumps(dict(status='passed', summary=summary,
                         scope='Task-level environment recovery, not runtime process-restart recovery.',
                         source_files=sum(len(row['source_sha256']) for row in evidence))))


if __name__ == '__main__':
    main()
