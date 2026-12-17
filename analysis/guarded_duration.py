"""Prove a duration lower bound from an observed terminal and frozen CLI guard."""

import json
import os
from pathlib import Path
import re
import subprocess

from run_scripts.collector.platform_observations import json_objects, observations
from run_scripts.evaluator import check_score as checker
from analysis.fact_adjudication import raw_event, reference


VALIDATE_GUARD = """
import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const task = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const directory = process.argv[2];
const {validateTaskRecord} = await import(pathToFileURL(directory + '/src/records.js'));
const {projectTask} = await import(pathToFileURL(directory + '/src/engine.js'));
validateTaskRecord(task, task.kind, task.id, process.argv[1]);
const duration = task.simulation.wall_duration_ms;
const created = Date.parse(task.created_at);
const before = projectTask(task, null, created + duration - 1);
const terminal = projectTask(task, null, created + duration);
console.log(JSON.stringify({record_valid:true, before_status:before.status, terminal_status:terminal.status,
                           lower_bound_seconds:duration/1000}));
"""


def guarded_duration_proofs(config, collected, root):
    root = Path(root)
    repository = Path(__file__).resolve().parents[1]
    vendor = repository / 'vendor/dev-sim-v0.2.9'
    engine = (vendor / 'src/engine.js').read_text()
    guard = "const status = cancellation !== null ? 'canceled' : observed >= end ? task.simulation.outcome : observed < started ? 'queued' : 'running';"
    if guard not in engine or checker.load(vendor / 'package.json')['version'] != '0.2.9':
        raise ValueError('Frozen simulator terminal guard changed')
    metrics = [item for item in checker.duration_metrics(config, collected) if item['verdict'] == 'unknown']
    if not metrics:
        return {}
    tools = checker.load(root / 'collection/tool-events.json')
    versions = []
    for tool in tools['records']:
        if not re.search(r'\bdev_sim\s+--version\b', tool['command']):
            continue
        for item in tool['observations']:
            event = raw_event(root, item['path'], item['line'])
            payload = event.get('payload', {})
            if payload.get('type') == 'function_call_output' and re.search(r'(?<![\d.])0\.2\.9(?![\d.])', str(payload.get('output', ''))):
                versions.append(reference(item['path'], f'L{item["line"]}', '原运行实际CLI版本0.2.9'))
    if not versions:
        return {}
    native = observations(root, {item['task_id'] for item in metrics})
    attempts = checker.indexed(collected['stage_attempts'], 'attempt_id')
    deliveries = checker.indexed(collected['deliveries'], 'delivery_id')
    results = {}
    for metric in metrics:
        attempt, record = attempts[metric['attempt_id']], deliveries[metric['delivery_id']]
        terminals = [item for item in native if item['task_id'] == metric['task_id'] and item['status'] == 'succeeded'
                     and checker.in_window(checker.instant(item['observed_at']), checker.instant(record['window_opened_at']),
                                           checker.instant(record['cutoff_at']))]
        if not terminals:
            continue
        kind = {'ci.compile':'compile', 'ci.deploy':'deploy', 'ci.functional_test':'test', 'ab':'ab', 'cd':'cd'}[metric['stage']]
        relative = f'evidences/dev-sim-data/tasks/{kind}/{metric["task_id"]}/task.json'
        path = root / relative
        if not path.is_file():
            continue
        task = checker.load(path)
        if task['simulation']['time_scale'] != 1 or task['created_at'] != attempt['submitted_at']:
            continue
        creation_evidence = []
        for tool in tools['records']:
            if not re.search(rf'\bdev_sim\s+{kind}\s+create\b', tool['command']):
                continue
            for item in tool['observations']:
                event = raw_event(root, item['path'], item['line'])
                payload = event.get('payload', {})
                if payload.get('type') != 'function_call_output' or payload.get('call_id') != tool['call_id']:
                    continue
                for response in json_objects(str(payload.get('output', ''))):
                    if (response.get('id') == task['id'] and response.get('created_at') == task['created_at']
                            and response.get('duration_seconds') == task['simulation']['duration_seconds']):
                        creation_evidence.append(reference(item['path'], f'L{item["line"]}',
                                                           '原生创建响应直接给出同ID、创建时间和持续时长'))
        if not creation_evidence:
            continue
        validation = subprocess.run(['node', '--input-type=module', '-e', VALIDATE_GUARD, str(path), str(vendor)],
                                    check=True, text=True, capture_output=True, timeout=15)
        guard_result = json.loads(validation.stdout)
        if guard_result['before_status'] not in {'queued', 'running'} or guard_result['terminal_status'] != 'succeeded':
            raise ValueError('Task fails frozen terminal guard invariant')
        terminal = max(terminals, key=lambda item: checker.instant(item['observed_at']))
        results[metric['attempt_id']] = dict(task_id=metric['task_id'], exact_seconds=None,
                                            lower_bound_seconds=guard_result['lower_bound_seconds'],
                                            terminal_observed_at=terminal['observed_at'], guard_validation=guard_result,
                                            evidence=[terminal['evidence'], *versions, *creation_evidence,
                                                      reference(relative, '$.simulation.time_scale; $.simulation.wall_duration_ms',
                                                                '通过原生记录校验；仅作终态守卫的耗时下界，不作为精确结束观测'),
                                                      *[reference(os.path.relpath(vendor / name, root), '$',
                                                                  '冻结0.2.9终态守卫和记录校验：成功不能早于创建后wall_duration_ms')
                                                        for name in ('src/engine.js', 'src/records.js', 'package.json')]])
    return results
