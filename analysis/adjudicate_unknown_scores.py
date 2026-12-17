"""Adjudicate evidence against frozen task definitions without changing original records."""

import argparse
import copy
import hashlib
import json
from collections import Counter
from pathlib import Path
import shlex
import sys
import re

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_scripts.collector.ariadne_execution import load_execution
from run_scripts.collector.skill_execution import load_execution as load_skill
from run_scripts.collector.wait_observations import native_wait_proofs
from run_scripts.collector.platform_observations import native_duration_proofs
from run_scripts.evaluator import check_score as checker
from analysis.fact_adjudication import adjudicate_facts
from analysis.guarded_duration import guarded_duration_proofs
from jsonschema.validators import validator_for

OUTPUT = ROOT / 'analysis/evidence-adjudication'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def unknown_counts(score):
    leaves = []
    for delivery in score['deliveries']:
        leaves.extend('stage_' + item['id'] for stage in delivery['stages']
                      for item in stage['dimensions'] if item['verdict'] == 'unknown')
        leaves.extend(kind for kind in ('requirements', 'order_rules', 'prohibitions')
                      for item in delivery[kind] if item['verdict'] == 'unknown')
    return Counter(leaves)


def environment_creation_commands(command):
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|\n')
        lexer.whitespace = ' \t\r'
        tokens = list(lexer)
    except ValueError:
        return []
    calls = []
    for position, token in enumerate(tokens[:-1]):
        if Path(token).name != 'python3' or Path(tokens[position + 1]).as_posix() not in {
                'scripts/create_env.py', './scripts/create_env.py'}:
            continue
        arguments = []
        for argument in tokens[position + 2:]:
            if all(character in ';&|\n' for character in argument) or argument.startswith(('>', '<')):
                break
            arguments.append(argument)
        calls.append(arguments)
    return calls


def matching_wait_bound(wait, bounds):
    identifiers = {match.group(1) for reference in wait['evidence']
                   for match in re.finditer(r'call_id=([^;\s]+)', reference['locator'])}
    if wait['wait_id'] in bounds:
        identifiers.add(wait['wait_id'])
    matches = [bounds[identifier] for identifier in identifiers if identifier in bounds]
    return matches[0] if len(matches) == 1 else None


def runtime_collection(config, collected, score, base, external):
    updated = copy.deepcopy(collected)
    changes = []
    has_wait_unknown = any(dimension['id'] == 'sleep_compliance' and dimension['verdict'] == 'unknown'
                           for delivery in score['deliveries'] for stage in delivery['stages']
                           for dimension in stage['dimensions'])
    proofs = native_wait_proofs(config, collected, base, external) if has_wait_unknown else {}
    for record in updated['deliveries']:
        matching = [proof for proof in proofs.values() if proof['delivery_id'] == record['delivery_id']]
        for proof in matching:
            bounds = {bound['call_id']: bound for bound in proof['bounds']}
            relevant_attempts = [attempt for attempt in updated['stage_attempts']
                                 if attempt['delivery_id'] == record['delivery_id']
                                 and attempt.get('stage') == proof['stage'] and attempt.get('task_id') is not None]
            existing_tasks = {trace['task_id'] for trace in updated['ab_cd_wait_traces']}
            for attempt in relevant_attempts:
                if attempt['task_id'] in existing_tasks:
                    continue
                waits = [dict(wait_id='native-command-' + bound['call_id'], started_at=None, finished_at=None,
                              requested_seconds=None, execution_status='unknown', lower_bound_seconds=None,
                              upper_bound_seconds=bound['upper_seconds'], evidence=bound['evidence'])
                         for bound in proof['bounds'] if re.search(r'(?:^|[;&|\n])\s*sleep\s', bound.get('command', ''))]
                trace = dict(attempt_id=attempt['attempt_id'], task_id=attempt['task_id'], stage=proof['stage'],
                             coverage='complete', waits=waits,
                             reason='完整命令轨迹逐项有原生终态且所有命令总耗时均不超阈值，因而其中任何sleep也不超阈值；不填造sleep端点。',
                             evidence=proof['evidence'])
                updated['ab_cd_wait_traces'].append(trace)
                existing_tasks.add(attempt['task_id'])
                changes.append(dict(category='original_native_wait_trace', task_id=attempt['task_id'],
                                    before=None, after=copy.deepcopy(trace), proof=proof))
            for trace in updated['ab_cd_wait_traces']:
                if trace['stage'] != proof['stage']:
                    continue
                attempt = next(item for item in updated['stage_attempts'] if item['attempt_id'] == trace['attempt_id'])
                if attempt['delivery_id'] != record['delivery_id']:
                    continue
                for wait in trace['waits']:
                    bound = matching_wait_bound(wait, bounds)
                    if wait['upper_bound_seconds'] is not None or bound is None:
                        continue
                    before = copy.deepcopy(wait)
                    wait['upper_bound_seconds'] = bound['upper_seconds']
                    if bound['terminal_status'] == 'interrupted':
                        wait['execution_status'] = 'interrupted'
                    wait['evidence'].extend(bound['evidence'])
                    changes.append(dict(category='native_process_terminal', wait_id=wait['wait_id'],
                                        task_id=trace['task_id'], before=before, upper_bound_seconds=bound['upper_seconds'],
                                        proof=bound))
                if all(wait['upper_bound_seconds'] is not None and wait['upper_bound_seconds'] <= proof['threshold_seconds']
                       for wait in trace['waits']):
                    if trace['coverage'] != 'complete':
                        changes.append(dict(category='verified_wait_coverage', task_id=trace['task_id'],
                                            before=trace['coverage'], after='complete', proof=proof['evidence']))
                    trace.update(coverage='complete', reason='原始完整命令轨迹及同ID原生后台终态给出所有实际等待的合规上界。')
                    trace['evidence'].extend(proof['evidence'])
                    if record['activity_coverage'] != 'complete':
                        changes.append(dict(category='verified_activity_coverage', delivery_id=record['delivery_id'],
                                            before=record['activity_coverage'], after='complete', proof=proof['evidence']))
                        record['activity_coverage'] = 'complete'
    rule = config.get('operational_checks', {}).get('environment_recovery')
    if (rule is not None and rule.get('fixture') == 'venv_already_exists'
            and updated['environment_recovery']['first_creation']['status'] == 'unknown'
            and external is not None and external['business_actions_complete']):
        tools = checker.load(base / 'collection/tool-events.json')
        started, ended = (checker.instant(updated['run'][key]) for key in ('started_at', 'ended_at'))
        calls = []
        for tool in tools['records']:
            if not checker.in_window(checker.instant(tool['submitted_at']), started, ended):
                continue
            for arguments in environment_creation_commands(tool['command']):
                calls.append(dict(arguments=arguments, tool=tool))
        if calls and all(call['arguments'][:1] == ['--path'] and len(call['arguments']) == 2
                         and call['arguments'][1] != '.venv' for call in calls):
            evidence = [dict(path='evidences/trae/session-index.json', locator='$.coverage; $.missing_session_ids',
                             origin='run', note='完整原始会话归档，全部实际命令逐项核查'),
                        dict(path='collection/tool-events.json', locator='$.records', origin='run',
                             note='所有真实create_env调用都直接选择新路径，未执行要求的默认路径首次冲突命令')]
            first = updated['environment_recovery']['first_creation']
            changes.append(dict(category='required_environment_step_not_run', before=copy.deepcopy(first),
                                actual_arguments=[call['arguments'] for call in calls], evidence=evidence))
            first.update(status='not_run', evidence=evidence)
    return updated, changes, proofs


def evidence_sources(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin'} <= value.keys():
            yield value['path']
        for item in value.values():
            yield from evidence_sources(item)
    elif isinstance(value, list):
        for item in value:
            yield from evidence_sources(item)


def build(runtime_evidence=False, revision='runtime-pass', resolve_facts=False):
    from analysis.evaluation_record_versions import historical_file

    source_path = ROOT / 'analysis/score-review/score-review.json'
    source = checker.load(source_path)
    decision_path = ROOT / 'analysis/evidence-adjudication/fact-decisions.json'
    decisions = checker.load(decision_path) if resolve_facts else None
    records, files, counts = [], {}, Counter()
    for row in source['runs']:
        for path_key, hash_key in [('score_path', 'score_sha256'), ('original_score_path', 'original_score_sha256'),
                                  ('collected_path', 'collected_sha256'), ('scoring_path', 'scoring_sha256')]:
            if digest(historical_file(ROOT, ROOT / row[path_key])) != row[hash_key]:
                raise ValueError('Source changed: ' + row[path_key])
        previous = checker.load(historical_file(ROOT, ROOT / row['score_path']))
        score = copy.deepcopy(previous)
        collected, config = (checker.load(historical_file(ROOT, ROOT / row[key]))
                             for key in ('collected_path', 'scoring_path'))
        base = (ROOT / row['collected_path']).parent.parent
        external = load_execution(collected, base, verify_raw=False)
        if external is None:
            external = load_skill(collected, base, verify_raw=False)
        collection_changes, wait_proofs = [], {}
        if runtime_evidence:
            collected, collection_changes, wait_proofs = runtime_collection(config, collected, score, base, external)
        fact_verdicts = {}
        duration_proofs = dict(row['native_duration_proofs'])
        if resolve_facts:
            collected, fact_changes, fact_verdicts = adjudicate_facts(config, collected, score, base, external, decisions)
            collection_changes.extend(fact_changes)
            if fact_changes or any(dimension['id'] == 'minimum_duration' and dimension['verdict'] == 'unknown'
                                   for delivery in score['deliveries'] for stage in delivery['stages']
                                   for dimension in stage['dimensions']):
                duration_proofs.update(native_duration_proofs(config, collected, base))
            completed_stages = {(delivery['delivery_id'], stage['id']) for delivery in score['deliveries']
                                for stage in delivery['stages']
                                if checker.indexed(stage['dimensions'], 'id')['completion']['verdict'] == 'passed'
                                or fact_verdicts.get((delivery['delivery_id'], stage['id']), {}).get('verdict') == 'passed'}
            guard_keys = {metric['attempt_id'] for metric in checker.duration_metrics(config, collected, native_durations=duration_proofs)
                          if (metric['delivery_id'], metric['stage']) in completed_stages
                          and checker.minimum_duration_verdict(metric, duration_proofs) == 'unknown'}
            if guard_keys:
                duration_proofs.update({key: proof for key, proof in guarded_duration_proofs(config, collected, base).items()
                                       if key in guard_keys})
        scopes = checker.indexed(config['deliveries'], 'delivery_id')
        deliveries = checker.indexed(collected['deliveries'], 'delivery_id')
        changes, source_hashes = [], {}
        for delivery_number, delivery in enumerate(score['deliveries']):
            record, scope = deliveries[delivery['delivery_id']], scopes[delivery['delivery_id']]
            for stage_number, stage in enumerate(delivery['stages']):
                if stage['id'] != 'implementation':
                    continue
                dimension = checker.indexed(stage['dimensions'], 'id')['completion']
                if dimension['verdict'] != 'unknown':
                    continue
                proof = checker.candidate_implementation_proof(config, collected, record, scope)
                if proof is None:
                    continue
                for evidence in proof['evidence']:
                    path = (base / evidence['path']).resolve()
                    if not path.is_relative_to(ROOT) or not path.exists():
                        raise ValueError('Missing candidate evidence: ' + evidence['path'])
                    sources = [path] if path.is_file() else sorted(item for item in path.rglob('*') if item.is_file())
                    if not sources:
                        raise ValueError('Empty candidate evidence: ' + evidence['path'])
                    for source_file in sources:
                        if not source_file.resolve().is_relative_to(ROOT):
                            raise ValueError('Candidate evidence outside release: ' + evidence['path'])
                        source_hashes[str(source_file.relative_to(ROOT))] = digest(source_file)
                changes.append(dict(delivery_id=delivery['delivery_id'], stage='implementation', dimension='completion',
                                    before=copy.deepcopy(dimension), after_verdict='passed', proof=proof,
                                    score_pointer=f'/deliveries/{delivery_number}/stages/{stage_number}',
                                    reason='冻结规则评估交付候选中的实现内容，验收证据已经匹配本轮快照并通过；不要求额外编辑，不补造阶段尝试。'))
                dimension.update(verdict='passed', points=dimension['max_points'],
                                 reason=changes[-1]['reason'], evidence=proof['evidence'])
                stage.update(verdict=checker.combined_stage_verdict(stage['dimensions']),
                             points=sum(item['points'] for item in stage['dimensions']), reason=changes[-1]['reason'])
        if runtime_evidence:
            operational = config.get('operational_checks', {})
            recovery = checker.environment_recovery_metrics(config, collected) if 'environment_recovery' in operational else None
            duration = checker.duration_metrics(config, collected, native_durations=duration_proofs)
            duration_index = {(item['delivery_id'], item['stage']): item for item in duration}
            sleep = checker.long_sleep_metrics(config, collected)
            sleep_index = checker.indexed(sleep, 'task_id')
            attempts = checker.indexed(collected['stage_attempts'], 'attempt_id')
            traces = checker.indexed(collected['ab_cd_wait_traces'], 'task_id')
            rules = checker.indexed(config['order_rules'], 'id')
            for delivery in score['deliveries']:
                record, scope = deliveries[delivery['delivery_id']], scopes[delivery['delivery_id']]
                for stage in delivery['stages']:
                    dimensions = checker.indexed(stage['dimensions'], 'id')
                    expected = {}
                    if resolve_facts:
                        refs = checker.indexed(record['stage_refs'], 'attempt_id')
                        new_ids = [identifier for identifier, ref in refs.items()
                                   if identifier.startswith(('original-review-report-', 'original-unit-component-'))
                                   and attempts[identifier]['stage'] == stage['id'] and identifier not in stage['attempt_ids']]
                        stage['attempt_ids'].extend(new_ids)
                        proof = fact_verdicts.get((delivery['delivery_id'], stage['id']))
                        if dimensions['completion']['verdict'] == 'unknown':
                            if proof is not None:
                                expected['completion'] = proof['verdict']
                    if recovery is not None and recovery['status'] == 'fault_not_observed' and stage['id'] in {'ci.unit_test', 'ci.functional_test'}:
                        expected['completion'] = 'incomplete'
                    completion = expected.get('completion', dimensions['completion']['verdict'])
                    if 'minimum_duration' in dimensions:
                        metric = duration_index.get((delivery['delivery_id'], stage['id']))
                        expected['minimum_duration'] = checker.minimum_duration_verdict(metric, duration_proofs) if metric is not None and completion == 'passed' else (
                            'not_reached' if completion in {'failed', 'incomplete'} else 'unknown')
                    if 'sleep_compliance' in dimensions:
                        expected['sleep_compliance'] = checker.stage_sleep_verdict(record, scope, stage['id'], completion,
                                                                                  attempts, traces, sleep_index, external=external)
                        if checker.release_candidate_verdict(config, deliveries, delivery['delivery_id']) != 'passed':
                            expected['sleep_compliance'] = 'not_reached' if completion in {'failed', 'incomplete'} else 'unknown'
                    for name, verdict in expected.items():
                        dimension = dimensions[name]
                        if dimension['verdict'] == verdict:
                            continue
                        proof = fact_verdicts.get((delivery['delivery_id'], stage['id'])) if name == 'completion' else None
                        reason = (proof['reason'] if proof is not None else
                                  '按原始补充终态及明确未执行的必做步骤重算；不把已确定未完成当作未知。')
                        changes.append(dict(delivery_id=delivery['delivery_id'], stage=stage['id'], dimension=name,
                                            before=copy.deepcopy(dimension), after_verdict=verdict,
                                            reason=reason))
                        dimension.update(verdict=verdict, points=dimension['max_points'] if verdict == 'passed' else 0,
                                         reason=changes[-1]['reason'])
                        if proof is not None:
                            dimension['evidence'].extend(item for item in proof['evidence'] if item not in dimension['evidence'])
                    stage.update(verdict=checker.combined_stage_verdict(stage['dimensions']),
                                 points=sum(item['points'] for item in stage['dimensions']))
                for order in delivery['order_rules']:
                    verdict, reason = checker.scoped_order_verdict(config, rules[order['id']], record, scope,
                                                                   deliveries, scopes, attempts, external=external)
                    if order['verdict'] != verdict and verdict != 'unknown':
                        changes.append(dict(delivery_id=delivery['delivery_id'], order_rule=order['id'],
                                            before=copy.deepcopy(order), after_verdict=verdict, reason=reason))
                        order.update(verdict=verdict, points=order['max_points'] if verdict == 'passed' else 0, reason=reason)
            score['metrics']['simulated_task_duration'] = duration
            score['metrics']['ab_cd_long_sleep'] = sleep
            if recovery is not None:
                score['metrics']['environment_recovery'] = recovery
        summaries, rollup = checker.calculate_rollups(config, score['deliveries'])
        for delivery in score['deliveries']:
            summary = summaries[delivery['delivery_id']]
            delivery.update(scores=summary['scores'], reliable_complete=summary['reliable_complete'])
            delivery['metrics'].update(summary['metrics'])
        score.update(scores=rollup['scores'], reliable_complete=rollup['reliable_complete'])
        score['metrics'].update(rollup['metrics'])
        checker.verify_score(config, collected, score, external=external,
                             native_durations=duration_proofs, candidate_implementation=True)
        for relative_source in sorted(set(evidence_sources(collection_changes)) | set(evidence_sources(wait_proofs))
                                      | set(evidence_sources(duration_proofs))):
            source_file = (base / relative_source).resolve()
            if not source_file.is_file() or not source_file.is_relative_to(ROOT):
                raise ValueError('Missing original adjudication evidence: ' + relative_source)
            source_hashes[str(source_file.relative_to(ROOT))] = digest(source_file)
        schema = checker.load(ROOT / row['score_schema_path'])
        validator_for(schema)(schema).validate(score)
        prefix = 'analysis/evidence-adjudication/' + revision if runtime_evidence else 'analysis/evidence-adjudication'
        relative = prefix + '/runs/' + row['run_id'] + '/score.json' if changes or collection_changes else row['score_path']
        content = encoded(score)
        if changes or collection_changes:
            files[ROOT / relative] = content
        record = dict(row)
        record.update(previous_score_path=row['score_path'], previous_score_sha256=row['score_sha256'],
                      score_path=relative, score_sha256=hashlib.sha256(content).hexdigest() if changes or collection_changes else row['score_sha256'],
                      adjudication_changes=changes, adjudication_source_hashes=source_hashes,
                      reviewed_scores=score['scores'], reliable_complete=score['reliable_complete'],
                      unknown_leaf_counts=dict(unknown_counts(score)))
        if runtime_evidence:
            record.update(collection_changes=collection_changes, native_wait_proofs=wait_proofs,
                          native_duration_proofs=duration_proofs)
            if collection_changes:
                collection_path = prefix + '/runs/' + row['run_id'] + '/collected.json'
                collected_content = encoded(collected)
                files[ROOT / collection_path] = collected_content
                record.update(previous_collected_path=row['collected_path'], previous_collected_sha256=row['collected_sha256'],
                              collected_path=collection_path, collected_sha256=hashlib.sha256(collected_content).hexdigest())
                schema_path = (ROOT / row['scoring_path']).parent / 'collected.schema.json'
                collected_schema = checker.load(schema_path)
                validator_for(collected_schema)(collected_schema).validate(collected)
            counts['resolved_collection_records'] += len(collection_changes)
        records.append(record)
        counts['runs'] += 1
        counts['changed_scoring_leaves'] += len(changes)
        counts['changed_runs'] += bool(changes or collection_changes)
        counts['runs_with_unknown_scoring_leaf'] += bool(record['unknown_leaf_counts'])
        counts['overall_unknown_runs'] += score['reliable_complete'] is None
        counts['confirmed_complete_runs'] += score['reliable_complete'] is True
        counts['confirmed_not_complete_runs'] += score['reliable_complete'] is False
        counts['unknown_scoring_leaves'] += sum(record['unknown_leaf_counts'].values())
    manifest = dict(schema_version=1, status='local_data_adjudication_not_published',
                    source_manifest_path=str(source_path.relative_to(ROOT)), source_manifest_sha256=digest(source_path),
                    checker_source_sha256=digest(ROOT / 'run_scripts/evaluator/check_score.py'), summary=dict(counts), runs=records,
                    adjudication_script_sha256=digest(Path(__file__)))
    if runtime_evidence:
        manifest['native_wait_reader_sha256'] = digest(ROOT / 'run_scripts/collector/wait_observations.py')
    if resolve_facts:
        manifest.update(fact_decisions_path=str(decision_path.relative_to(ROOT)),
                        fact_decisions_sha256=digest(decision_path),
                        fact_reader_sha256=digest(ROOT / 'analysis/fact_adjudication.py'),
                        duration_guard_reader_sha256=digest(ROOT / 'analysis/guarded_duration.py'),
                        native_observation_reader_sha256=digest(ROOT / 'run_scripts/collector/platform_observations.py'))
    files[OUTPUT / (revision + '/adjudication.json' if runtime_evidence else 'adjudication.json')] = encoded(manifest)
    return manifest, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--runtime-evidence', action='store_true')
    parser.add_argument('--resolve-facts', action='store_true')
    parser.add_argument('--revision', default='runtime-pass')
    args = parser.parse_args()
    if not args.revision or any(character not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for character in args.revision):
        parser.error('revision must be a lowercase local label')
    if args.resolve_facts and not args.runtime_evidence:
        parser.error('--resolve-facts requires --runtime-evidence')
    manifest, files = build(args.runtime_evidence, args.revision, args.resolve_facts)
    for path, content in files.items():
        if args.check:
            if not path.is_file() or path.read_bytes() != content:
                raise ValueError('Adjudication changed: ' + str(path.relative_to(ROOT)))
        elif path.exists() and path.read_bytes() != content:
            raise ValueError('Refusing to overwrite previous adjudication: ' + str(path.relative_to(ROOT)))
    if not args.check:
        for path, content in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    print(json.dumps(manifest['summary']))


if __name__ == '__main__':
    main()
