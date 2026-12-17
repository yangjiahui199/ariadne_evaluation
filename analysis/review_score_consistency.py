"""Reconcile frozen scores with evidence, keeping every original input intact."""

import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_scripts.collector.ariadne_execution import load_execution
from run_scripts.collector.skill_execution import load_execution as load_skill
from run_scripts.collector.platform_observations import native_duration_proofs
from run_scripts.evaluator import check_score as checker
from analysis.evaluation_record_versions import historical_file

OUTPUT = ROOT / 'analysis/score-review'


def digest(path):
    return hashlib.sha256(historical_file(ROOT, Path(path)).read_bytes()).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def semantic(value):
    return {key: item for key, item in value.items() if key not in {'reason', 'evidence'}}


def review_run(index):
    original_path = index.get('original_score_path', index['score_path'])
    config = checker.load(ROOT / index['scoring_path'])
    collected = checker.load(historical_file(ROOT, ROOT / index['collected_path']))
    original = checker.load(historical_file(ROOT, ROOT / original_path))
    score = copy.deepcopy(original)
    root = (ROOT / index['collected_path']).parent.parent
    external = load_execution(collected, root, verify_raw=False)
    if external is None:
        external = load_skill(collected, root, verify_raw=False)
    error = None
    try:
        checker.verify_score(config, collected, original, external=external)
    except ValueError as failure:
        error = str(failure)
    proofs = native_duration_proofs(config, collected, root)
    records = checker.indexed(collected['deliveries'], 'delivery_id')
    scopes = checker.indexed(config['deliveries'], 'delivery_id')
    attempts = checker.indexed(collected['stage_attempts'], 'attempt_id')
    traces = checker.indexed(collected['ab_cd_wait_traces'], 'task_id')
    duration = checker.duration_metrics(config, collected, native_durations=proofs)
    duration_index = {(row['delivery_id'], row['stage']): row for row in duration}
    sleeps = checker.long_sleep_metrics(config, collected)
    sleep_index = checker.indexed(sleeps, 'task_id')
    changes = []
    for delivery in score['deliveries']:
        record = records[delivery['delivery_id']]
        scope = scopes[delivery['delivery_id']]
        refs = checker.indexed(record['stage_refs'], 'attempt_id')
        opened, cutoff = (checker.instant(record[key]) for key in ('window_opened_at', 'cutoff_at'))
        for stage in delivery['stages']:
            dimensions = checker.indexed(stage['dimensions'], 'id')

            def set_verdict(name, verdict, reason, category):
                row = dimensions[name]
                if row['verdict'] == verdict:
                    return
                changes.append(dict(category=category, delivery=record['delivery_id'], stage=stage['id'],
                                    dimension=name, before=copy.deepcopy(row), after_verdict=verdict,
                                    after_points=row['max_points'] if verdict == 'passed' else 0,
                                    reason=reason,
                                    collected_pointer=f'/deliveries/{collected["deliveries"].index(record)}',
                                    window_opened_at=record['window_opened_at'], cutoff_at=record['cutoff_at']))
                row.update(verdict=verdict, points=row['max_points'] if verdict == 'passed' else 0,
                           reason=reason)

            if dimensions['completion']['verdict'] == 'passed' and not any(
                    checker.supports_stage(record, scope, refs[attempt_id], attempts[attempt_id], opened, cutoff,
                                           allow_missing_timing='minimum_duration' in dimensions)
                    for attempt_id in stage['attempt_ids']):
                set_verdict('completion', 'unknown',
                            '候选需求验收不等于本轮阶段证据；缺少归档规则要求的有效阶段引用。'
                            '不要求凭空新增编辑，不补造尝试，也不把缺证据冒充确认失败。',
                            'insufficient_stage_evidence')
            completion = dimensions['completion']['verdict']
            if 'minimum_duration' in dimensions:
                metric = duration_index.get((record['delivery_id'], stage['id']))
                verdict = checker.minimum_duration_verdict(metric, proofs) if metric is not None and completion == 'passed' else (
                    'not_reached' if completion in {'failed', 'incomplete'} else 'unknown')
                reason = metric['reason'] if metric is not None and completion == 'passed' else (
                    '没有合格的最终成功阶段，不把等待时间当作成功任务时长。')
                set_verdict('minimum_duration', verdict, reason,
                            'verified_native_duration' if verdict == 'passed' else 'insufficient_duration_evidence')
            if 'sleep_compliance' in dimensions:
                verdict = checker.stage_sleep_verdict(record, scope, stage['id'], completion, attempts,
                                                       traces, sleep_index, external=external)
                set_verdict('sleep_compliance', verdict,
                            '按归档截止窗口检查整个相关平台任务区间；sleep进程结束不等于平台任务终态。'
                            '未观察到任务终态且没有截止前已证实的超限，等待合规仍为证据不足，不判违规。',
                            'insufficient_wait_evidence' if verdict == 'unknown' else 'verified_wait_verdict')
            stage['points'] = sum(row['points'] for row in dimensions.values())
            stage['verdict'] = checker.combined_stage_verdict(dimensions.values())
            if any(row['delivery'] == record['delivery_id'] and row['stage'] == stage['id'] for row in changes):
                stage['reason'] = '证据复核后的阶段结论；各维度分值及具体依据见dimensions，原判定保留在修正记录中。'
    for name, expected in [('simulated_task_duration', duration), ('ab_cd_long_sleep', sleeps)]:
        if [semantic(row) for row in score['metrics'][name]] != [semantic(row) for row in expected]:
            score['metrics'][name] = expected
    summaries, rollups = checker.calculate_rollups(config, score['deliveries'])
    for delivery in score['deliveries']:
        summary = summaries[delivery['delivery_id']]
        delivery.update(scores=summary['scores'], reliable_complete=summary['reliable_complete'])
        delivery['metrics'].update(summary['metrics'])
    score.update(scores=rollups['scores'], reliable_complete=rollups['reliable_complete'])
    score['metrics'].update(rollups['metrics'])
    checker.verify_score(config, collected, score, external=external, native_durations=proofs)
    from jsonschema.validators import validator_for
    schema_path = (ROOT / index['scoring_path']).parent / 'score.schema.json'
    schema = checker.load(schema_path)
    validator_for(schema)(schema).validate(score)
    changed = score != original
    relative = 'analysis/score-review/runs/' + index['run_id'] + '/score.json' if changed else original_path
    sources = {}
    for proof in proofs.values():
        for evidence in proof['evidence']:
            source = str((root / evidence['path']).relative_to(ROOT))
            sources[source] = digest(ROOT / source)
    if any(row['category'] == 'insufficient_stage_evidence' for row in changes):
        source = str((root / 'collection/tool-events.json').relative_to(ROOT))
        sources[source] = digest(ROOT / source)
    record = dict(experiment=index['experiment'], run_id=index['run_id'], case_id=index['case_id'],
                  mode=index['mode'], repeat=str(index['repeat']), original_score_path=original_path,
                  original_score_sha256=digest(ROOT / original_path), score_path=relative,
                  score_sha256=hashlib.sha256(encoded(score)).hexdigest() if changed else digest(ROOT / original_path),
                  collected_path=index['collected_path'], collected_sha256=digest(ROOT / index['collected_path']),
                  scoring_path=index['scoring_path'], scoring_sha256=digest(ROOT / index['scoring_path']),
                  original_check_error=error, reviewed_check='passed', original_scores=original['scores'],
                  reviewed_schema_check='passed', score_schema_path=str(schema_path.relative_to(ROOT)),
                  score_schema_sha256=digest(schema_path),
                  reviewed_scores=score['scores'], changes=changes, native_duration_proofs=proofs,
                  additional_source_hashes=sources, changed=changed)
    return record, encoded(score) if changed else None


def build():
    with (ROOT / 'paper_artifacts/run-index.csv').open(newline='') as stream:
        runs = [row for row in csv.DictReader(stream) if row['experiment'] != 'swe']
    if len(runs) != 400 or len({row['run_id'] for row in runs}) != 400:
        raise ValueError('Expected the same 400 long-horizon runs')
    records, files = [], {}
    for index in runs:
        record, content = review_run(index)
        records.append(record)
        if content is not None:
            files[ROOT / record['score_path']] = content
    manifest = dict(schema_version=1, base_revision='28f13480860d37837017eac24543e4fbe055468b',
                    status='local_review_not_published', checked_runs=400,
                    original_failed_runs=sum(row['original_check_error'] is not None for row in records),
                    reviewed_passed_runs=400, changed_runs=sum(row['changed'] for row in records),
                    protocol='Frozen weights, scopes, windows and thresholds. Native simulator actual elapsed '
                    'or a verified lower bound followed by same-task success can prove the minimum. '
                    'This explicit evidence-equivalence clarification is separate from the frozen endpoint-only checker. '
                    'No predicted finish times, copied logs, query-interval estimates, new attempts or model reruns.',
                    checker_source_sha256=digest(ROOT / 'run_scripts/evaluator/check_score.py'),
                    native_reader_source_sha256=digest(ROOT / 'run_scripts/collector/platform_observations.py'),
                    runs=records)
    files[OUTPUT / 'score-review.json'] = encoded(manifest)
    return manifest, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--refresh-generated', action='store_true')
    args = parser.parse_args()
    manifest, files = build()
    if args.refresh_generated:
        previous_path = OUTPUT / 'score-review.json'
        if previous_path.exists():
            previous = checker.load(previous_path)
            for record in previous['runs']:
                if record['changed'] and digest(ROOT / record['score_path']) != record['score_sha256']:
                    raise ValueError('Generated review was changed outside this tool: ' + record['score_path'])
    for path, content in files.items():
        if args.check:
            if not path.exists() or path.read_bytes() != content:
                raise ValueError('Review output differs: ' + str(path.relative_to(ROOT)))
        elif path.exists() and path.read_bytes() != content and not args.refresh_generated:
            raise ValueError('Refusing to overwrite a different review: ' + str(path.relative_to(ROOT)))
    if not args.check:
        for path, content in files.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    print(json.dumps({key: manifest[key] for key in ('status', 'checked_runs', 'original_failed_runs',
                                                   'reviewed_passed_runs', 'changed_runs')}))


if __name__ == '__main__':
    main()
