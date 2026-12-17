import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from statistics import mean


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path(__file__).resolve().parent
PLANS = [
    ('effect', 'run_scripts/expers/ariadne-effectiveness-full/experiment.json',
     'run_scripts/batches/ariadne-effect-full',
     ['Harness (Ariadne)', 'Workflow Skill', 'Native TRAE', 'CodeFlow']),
    ('ablation', 'run_scripts/expers/ariadne-ablation-full/experiment.json',
     'run_scripts/batches/ariadne-ablation-full-deepseekv4',
     ['Full harness', 'No objective/completion', 'Summary-only context', 'No prescribed workflow']),
    ('swe', 'swe-bench-verified-cases/run_scripts/expers/swe-bench-verified-repeat3/experiment.json',
     'swe-bench-verified-cases/run_scripts/batches/swe-bench-verified-repeat3',
     ['Harness (Ariadne)', 'Native TRAE']),
]
COMPONENTS = [('requirement_score', 'requirements', 25.0),
              ('stage_score', 'stages', 50.0), ('order_score', 'order', 25.0)]


def load(relative):
    return json.loads((ROOT / relative).read_text())


def digest(relative):
    return hashlib.sha256((ROOT / relative).read_bytes()).hexdigest()


def case_average(records, field):
    grouped = defaultdict(list)
    for record in records:
        value = record[field]
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            raise ValueError(f'Invalid {field}: {record["score_path"]}')
        grouped[record['case_id']].append(value)
    return mean(mean(values) for values in grouped.values())


def score_components(scores):
    result = {}
    for field, source, maximum in COMPONENTS:
        value = scores[source]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f'Invalid raw component score: {source}')
        if not math.isclose(scores['max_' + source], maximum, abs_tol=1e-9):
            raise ValueError(f'Expected {maximum} available points for {source}')
        if value < 0 or value > maximum + 1e-9:
            raise ValueError(f'Component score outside its budget: {source}')
        result[field] = value
        result[field + '_max'] = scores['max_' + source]
    if not math.isclose(math.fsum(result[field] for field, source, maximum in COMPONENTS),
                        scores['total'], abs_tol=1e-9):
        raise ValueError('Raw component scores do not sum to the total')
    if not math.isclose(scores['max_total'], 100.0, abs_tol=1e-9):
        raise ValueError('Expected a 100-point long-horizon rubric')
    return result


def executed_nodes(record):
    directory = Path(record['score_path']).parents[1] / 'evidences/ariadne/sessions'
    sessions = sorted(path for path in (ROOT / directory).iterdir() if path.is_dir())
    if not sessions:
        raise ValueError(f'Missing Ariadne session evidence: {record["score_path"]}')
    sources = []
    for session in sessions:
        relative = session.relative_to(ROOT)
        identity = load(relative / 'session.json')['session_id']
        index_path = relative / 'steps_index.jsonl'
        metadata_path = relative / 'steps_index.meta.json'
        entries = [json.loads(line) for line in (ROOT / index_path).read_text().splitlines() if line.strip()]
        step_ids = {entry['step_id'] for entry in entries}
        if len(entries) != load(metadata_path)['indexed_step_count'] or len(step_ids) != len(entries):
            raise ValueError(f'Incomplete or duplicate Step index: {index_path}')
        if step_ids != {path.stem for path in (session / 'steps').glob('*.json')}:
            raise ValueError(f'Step index differs from archived snapshots: {index_path}')
        count, started_attempts = 0, 0
        for entry in entries:
            step = load(relative / 'steps' / (entry['step_id'] + '.json'))
            if (step['step_id'], step['session_id'], step['node_ref']) != (entry['step_id'], identity, entry['node_ref']):
                raise ValueError(f'Step identity mismatch: {index_path}')
            started = 0
            for attempt_id in step['attempt_ids']:
                attempt = load(relative / 'attempts' / attempt_id / 'attempt.json')
                if (attempt['attempt_id'], attempt['step_id'], attempt['session_id']) != (attempt_id, entry['step_id'], identity):
                    raise ValueError(f'Attempt identity mismatch: {index_path}')
                if attempt.get('started_at'):
                    datetime.fromisoformat(attempt['started_at'])
                    started += 1
            count += int(started > 0)
            started_attempts += started
        sources.append(dict(session_id=identity, node_count=count, indexed_steps=len(entries),
                            started_attempts=started_attempts, step_index_path=str(index_path),
                            step_index_sha256=digest(index_path), step_index_meta_path=str(metadata_path),
                            step_index_meta_sha256=digest(metadata_path)))
    return sum(source['node_count'] for source in sources), sources


def read_plan(plan):
    experiment, config_path, batch, labels = plan
    config = load(config_path)
    rows, records = [], []
    for mode, label in zip(config['modes'], labels, strict=True):
        selected = []
        for case_id in config['case_ids']:
            for repeat in range(1, config['repeat'] + 1):
                directory = f'{batch}/{case_id}/{mode["id"]}/repeat-{repeat}'
                score_path = f'{directory}/evaluation/score.json'
                score = load(score_path)
                identity = score['run']
                if (identity['case_id'], identity['mode'], identity['repeat']) != (case_id, mode['id'], repeat):
                    raise ValueError(f'Run identity mismatch: {score_path}')
                record = dict(experiment=experiment, case_id=case_id, mode=mode['id'],
                              repeat=repeat, run_id=identity['run_id'], score_path=score_path,
                              score_sha256=digest(score_path),
                              collected_path=f'{directory}/collection/collected.json')
                record['collected_sha256'] = digest(record['collected_path'])
                record['scoring_path'] = f'{directory}/case_snapshot/evaluation/scoring.json'
                record['scoring_origin'] = 'run_snapshot'
                if experiment == 'swe':
                    record['scoring_path'] = f'swe-bench-verified-cases/benchmark_cases/{case_id}/evaluation/scoring.json'
                    record['scoring_origin'] = 'frozen_subset_definition'
                if (ROOT / record['scoring_path']).exists():
                    record['scoring_sha256'] = digest(record['scoring_path'])
                else:
                    raise ValueError(f'Missing scoring definition: {score_path}')
                metrics = score['metrics']
                if experiment == 'swe':
                    if score['schema_version'] != 'swebench.score/v1' or not isinstance(metrics['resolved'], bool):
                        raise ValueError(f'Invalid SWE score: {score_path}')
                    elapsed = (datetime.fromisoformat(identity['ended_at']) -
                               datetime.fromisoformat(identity['started_at'])).total_seconds()
                    record.update(resolved=metrics['resolved'], infra_failure=metrics['infra_failure'],
                                  tokens=metrics['model_usage']['total_tokens'],
                                  usage_coverage=metrics['model_usage']['coverage'], wall_seconds=elapsed)
                else:
                    if score['schema_version'] != 6:
                        raise ValueError(f'Invalid long-task schema: {score_path}')
                    reliable = score['reliable_complete']
                    if reliable is not None and not isinstance(reliable, bool):
                        raise ValueError(f'Invalid completion verdict: {score_path}')
                    scores = score['scores']
                    normalized = 100 * scores['total'] / scores['max_total']
                    if not math.isclose(normalized, scores['normalized_total'], abs_tol=1e-9):
                        raise ValueError(f'Invalid normalized score: {score_path}')
                    record.update(reliable=reliable, score=scores['normalized_total'],
                                  requirements=metrics['requirement_pass_rate'],
                                  stages=metrics['weighted_stage_completion_rate'],
                                  order=metrics['order_compliance_rate'],
                                  evidence=metrics['evidence_coverage_rate'],
                                  tokens=metrics['total_tokens'], tokens_complete=metrics['token_usage_complete'],
                                  wall_seconds=metrics['wall_time_seconds'])
                    record.update(score_components(scores))
                    if experiment == 'ablation':
                        count, sources = executed_nodes(record)
                        record.update(node_count=count, node_count_sources=json.dumps(sources))
                selected.append(record)
        row = dict(mode=mode['id'], label=label, runs=len(selected),
                   hours=case_average(selected, 'wall_seconds') / 3600,
                   tokens_m=case_average(selected, 'tokens') / 1_000_000)
        if experiment == 'swe':
            row.update(resolved=sum(record['resolved'] for record in selected),
                       infra_failures=sum(record['infra_failure'] is True for record in selected),
                       coverage=sorted({record['usage_coverage'] for record in selected}))
        else:
            if not all(record['tokens_complete'] is True for record in selected):
                raise ValueError(f'Incomplete long-task token ledger: {mode["id"]}')
            row.update(true=sum(record['reliable'] is True for record in selected),
                       false=sum(record['reliable'] is False for record in selected),
                       unknown=sum(record['reliable'] is None for record in selected))
            for field in ['score', 'requirements', 'stages', 'order', 'evidence']:
                row[field] = case_average(selected, field)
            for field, source, maximum in COMPONENTS:
                row[field] = case_average(selected, field)
                row[field + '_max'] = maximum
            if experiment == 'ablation':
                row['nodes'] = case_average(selected, 'node_count')
        rows.append(row)
        records.extend(selected)
    return dict(id=experiment, config=config_path, config_sha256=digest(config_path), batch=batch,
                case_ids=config['case_ids'], repeat=config['repeat'], rows=rows), records


def table(caption, label, columns, headers, rows, wide=False, placement='tbp'):
    environment = 'table*' if wide else 'table'
    lines = [f'\\begin{{{environment}}}[{placement}]', '\\centering', '\\small',
             '\\setlength{\\tabcolsep}{4pt}', '\\renewcommand{\\arraystretch}{1.08}',
             f'\\caption{{{caption}}}', f'\\label{{{label}}}',
             f'\\begin{{tabular}}{{{columns}}}', '\\toprule',
             ' & '.join(headers) + r' \\', '\\midrule']
    lines.extend(' & '.join(str(value) for value in row) + r' \\' for row in rows)
    lines.extend(['\\bottomrule', '\\end{tabular}', f'\\end{{{environment}}}', ''])
    return '\n'.join(lines)


def generate_tables(experiments, records):
    results = {}
    effect, ablation, swe = experiments
    results['main-results.tex'] = table(
        'Main long-horizon comparison (50 runs per method). Requirement, stage, and order scores have maxima of 25, 50, and 25 points; their sum is the total.',
        'tab:main-results', 'lrrrr', ['Method', 'Req. /25', 'Stage /50', 'Order /25', 'Total /100'],
        [[row['label'], *[f'{row[field]:.2f}' for field, source, maximum in COMPONENTS],
          f'{row["score"]:.2f}'] for row in effect['rows']])
    results['ablation-results.tex'] = table(
        'Separate mechanism ablation (50 runs per configuration). Requirement, stage, and order scores have maxima of 25, 50, and 25 points.',
        'tab:ablation-results', 'lrrrr', ['Configuration', 'Req. /25', 'Stage /50', 'Order /25', 'Total /100'],
        [[row['label'], *[f'{row[field]:.2f}' for field, source, maximum in COMPONENTS],
          f'{row["score"]:.2f}'] for row in ablation['rows']])
    for experiment, name in [(effect, 'main-cost'), (ablation, 'ablation-cost')]:
        node_columns = ['Nodes'] if experiment['id'] == 'ablation' else []
        node_caption = ' Nodes count started Step instances, with retries of the same Step counted once.' if node_columns else ''
        results[name + '.tex'] = table(
            'Execution cost. Values are per-run means over 50 runs per method/configuration; token ledgers are complete.' + node_caption,
            'tab:' + name, 'lrr' + ('r' if node_columns else ''), ['Method/configuration', 'Tokens (M)', 'Time (h)', *node_columns],
            [[row['label'], f'{row["tokens_m"]:.2f}', f'{row["hours"]:.2f}',
              *([f'{row["nodes"]:.2f}'] if node_columns else [])] for row in experiment['rows']])
    for experiment in [effect, ablation]:
        prefix = experiment['id']
        results[f'{prefix}-quality.tex'] = table(
            'Mean component scores, in points: requirement /25, stage /50, order /25, and total /100. Values are read from archived scores, not converted from rounded rates.',
            f'tab:{prefix}-quality', 'lrrrr', ['Method/configuration', 'Req. /25', 'Stage /50', 'Order /25', 'Total /100'],
            [[row['label'], *[f'{row[field]:.2f}' for field, source, maximum in COMPONENTS],
              f'{row["score"]:.2f}'] for row in experiment['rows']], True)
        node_columns = ['Nodes'] if prefix == 'ablation' else []
        node_caption = ' Nodes count started Step instances, with retries of the same Step counted once.' if node_columns else ''
        results[f'{prefix}-outcomes.tex'] = table(
            'Execution cost. Values are per-run means over 50 runs per method/configuration; token ledgers are complete.' + node_caption,
            f'tab:{prefix}-outcomes', 'lrr' + ('r' if node_columns else ''), ['Method/configuration', 'Tokens (M)', 'Time (h)', *node_columns],
            [[row['label'], f'{row["tokens_m"]:.2f}', f'{row["hours"]:.2f}',
              *([f'{row["nodes"]:.2f}'] if node_columns else [])] for row in experiment['rows']], True)
        matrix = []
        for index, case_id in enumerate(experiment['case_ids'], 1):
            values = [case_average([record for record in records if record['experiment'] == prefix and
                                   record['case_id'] == case_id and record['mode'] == row['mode']], 'score')
                      for row in experiment['rows']]
            matrix.append([f'C{index:02d}', *[f'{value:.2f}' for value in values]])
        headers = ['Case', 'Harness', 'Skill', 'TRAE', 'CodeFlow'] if prefix == 'effect' else ['Case', 'Full', 'No gate', 'Summary', 'No WF']
        results[f'{prefix}-cases.tex'] = table(
            'Per-case total scores /100, averaged over two repeats. Case identifiers refer to Table~\\ref{tab:case-manifest}; individual repeat verdicts and hashes remain in the evidence index.',
            f'tab:{prefix}-cases', 'lrrrr', headers, matrix)
    manifest = []
    for index, case_id in enumerate(effect['case_ids'], 1):
        case = load(f'benchmark_cases/{case_id}/case.json')
        scoring = load(f'benchmark_cases/{case_id}/evaluation/scoring.json')
        manifest.append([f'C{index:02d}', f'\\nolinkurl{{{case_id}}}', len(case['messages']), len(scoring['deliveries'])])
    results['case-manifest.tex'] = table(
        'Long-horizon benchmark inventory. Messages are inputs, whereas deliveries are independently assessed checkpoints; they need not coincide.',
        'tab:case-manifest', 'lp{4.5in}rr', ['ID', 'Repository-relative case directory', 'Messages', 'Deliveries'], manifest, True)
    swe_rows = []
    for case_id in swe['case_ids']:
        project, issue = case_id.rsplit('-', 1)
        project = project.split('__')[0]
        values = [sum(record['resolved'] for record in records if record['experiment'] == 'swe' and
                      record['case_id'] == case_id and record['mode'] == row['mode']) for row in swe['rows']]
        swe_rows.append([project, issue, *[f'{value}/3' for value in values]])
    results['swe-cases.tex'] = table(
        'Selected SWE-bench Verified instances and resolved repeats. Project/issue pairs map to the exact upstream IDs in the frozen manifest.',
        'tab:swe-cases', 'llrr', ['Project', 'Issue', 'Harness', 'TRAE'], swe_rows, placement='htbp')
    results['swe-results.tex'] = table(
        'SWE-bench Verified results under the native resolved criterion: 35 instances and three repeats per method.',
        'tab:swe-results', 'lrr', ['Method', 'Resolved', 'Rate (\\%)'],
        [[row['label'], f'{row["resolved"]}/{row["runs"]}', f'{100*row["resolved"]/row["runs"]:.2f}'] for row in swe['rows']])
    results['swe-cost.tex'] = table(
        'SWE-bench cost. Observed tokens are partial session measurements; time is in seconds.',
        'tab:swe-cost', 'lrr', ['Method', 'Observed tokens (M)', 'Time (s)'],
        [[row['label'], f'{row["tokens_m"]:.2f}', f'{row["hours"]*3600:.2f}'] for row in swe['rows']])
    return results


def case_score_rows(experiments, records):
    result = []
    for experiment in experiments:
        if experiment['id'] == 'swe':
            continue
        for index, case_id in enumerate(experiment['case_ids'], 1):
            for method in experiment['rows']:
                selected = [record for record in records if record['experiment'] == experiment['id']
                            and record['case_id'] == case_id and record['mode'] == method['mode']]
                row = dict(experiment=experiment['id'], case_label=f'C{index:02d}', case_id=case_id,
                           mode=method['mode'], label=method['label'], repeats=len(selected))
                for field, source, maximum in COMPONENTS:
                    row[field] = case_average(selected, field)
                    row[field + '_max'] = maximum
                row['score'] = case_average(selected, 'score')
                result.append(row)
    return result


def stage_score_rows(records):
    result = []
    for record in records:
        if record['experiment'] == 'swe':
            continue
        score = load(record['score_path'])
        stages = []
        for delivery_index, delivery in enumerate(score['deliveries']):
            for stage_index, stage in enumerate(delivery['stages']):
                stages.append(stage)
                result.append(dict(experiment=record['experiment'], case_id=record['case_id'],
                                   mode=record['mode'], repeat=record['repeat'], run_id=record['run_id'],
                                   delivery_id=delivery['delivery_id'], stage_id=stage['id'],
                                   points=stage['points'], max_points=stage['max_points'],
                                   attempt_ids=json.dumps(stage['attempt_ids']), score_path=record['score_path'],
                                   score_sha256=record['score_sha256'],
                                   score_pointer=f'/deliveries/{delivery_index}/stages/{stage_index}',
                                   collected_path=record['collected_path'],
                                   collected_sha256=record['collected_sha256']))
        if not math.isclose(math.fsum(stage['points'] for stage in stages), record['stage_score'], abs_tol=1e-9):
            raise ValueError(f'Stage scores do not match the run total: {record["score_path"]}')
        if not math.isclose(math.fsum(stage['max_points'] for stage in stages), record['stage_score_max'], abs_tol=1e-9):
            raise ValueError(f'Stage budgets do not match the run rubric: {record["score_path"]}')
    return result


def write_csv(path, records):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def node_count_rows(records):
    rows = []
    for record in records:
        if record['experiment'] == 'ablation':
            for source in json.loads(record['node_count_sources']):
                rows.append(dict(experiment=record['experiment'], case_id=record['case_id'],
                                 mode=record['mode'], repeat=record['repeat'], run_id=record['run_id'], **source))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--latex-dir', type=Path)
    args = parser.parse_args()
    experiments, records = [], []
    for plan in PLANS:
        experiment, selected = read_plan(plan)
        experiments.append(experiment)
        records.extend(selected)
    if len(records) != 610:
        raise ValueError('Expected 610 score records')
    summary = dict(source='Existing scores only; no new model calls or rescoring',
                   aggregation='Repeat mean within case, then equal case mean',
                   reported_long_horizon_metrics={field: dict(source='scores.' + source, maximum=maximum,
                                                              unit='points') for field, source, maximum in COMPONENTS},
                   diagnostic_rate_fields=['requirements', 'stages', 'order', 'evidence'],
                   reported_node_metric=dict(experiment='ablation', unit='started Step instances per run',
                                             aggregation='Repeat mean within case, then equal case mean',
                                             retries='Count each Step once, regardless of its Attempt count',
                                             source='Archived Ariadne Step indexes and Step/Attempt snapshots'),
                   experiments=experiments)
    (OUTPUT / 'paper-results.json').write_text(json.dumps(summary, indent=2) + '\n')
    fields = list(dict.fromkeys(field for record in records for field in record))
    with (OUTPUT / 'run-index.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: 'unknown' if value is None else value for key, value in record.items()} for record in records)
    cases = case_score_rows(experiments, records)
    stages = stage_score_rows(records)
    write_csv(OUTPUT / 'case-scores.csv', cases)
    write_csv(OUTPUT / 'stage-scores.csv', stages)
    nodes = node_count_rows(records)
    write_csv(OUTPUT / 'node-counts.csv', nodes)
    for directory in [OUTPUT / 'tables', *([args.latex_dir] if args.latex_dir else [])]:
        directory.mkdir(parents=True, exist_ok=True)
        for name, content in generate_tables(experiments, records).items():
            (directory / name).write_text(content)
    print(json.dumps(dict(runs=len(records), tables=len(generate_tables(experiments, records)), experiments=3,
                          case_score_rows=len(cases), stage_score_rows=len(stages), node_count_rows=len(nodes))))


if __name__ == '__main__':
    main()
