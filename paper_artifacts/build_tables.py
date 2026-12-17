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
    directory = Path(record.get('original_score_path', record['score_path'])).parents[1] / 'evidences/ariadne/sessions'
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


def cd_completion(score):
    stages = [(delivery_index, stage_index, stage)
              for delivery_index, delivery in enumerate(score['deliveries'])
              for stage_index, stage in enumerate(delivery['stages']) if stage['id'] == 'cd']
    if len(stages) != 1:
        raise ValueError('Expected one required final CD stage per long-horizon run')
    delivery_index, stage_index, stage = stages[0]
    dimensions = [(index, dimension) for index, dimension in enumerate(stage['dimensions'])
                  if dimension['id'] == 'completion']
    if len(dimensions) != 1:
        raise ValueError('Expected one CD business-completion dimension')
    dimension_index, completion = dimensions[0]
    pointer = f'/deliveries/{delivery_index}/stages/{stage_index}'
    return dict(cd_completed=int(completion['verdict'] == 'passed'),
                cd_stage_verdict=stage['verdict'], cd_completion_verdict=completion['verdict'],
                cd_score_pointer=pointer, cd_completion_pointer=f'{pointer}/dimensions/{dimension_index}',
                cd_attempt_ids=json.dumps(stage['attempt_ids']))


def read_plan(plan):
    experiment, config_path, batch, labels = plan
    config = load(config_path)
    current_path = ROOT / 'analysis/evaluation-records/run-index.csv'
    current = {}
    if experiment != 'swe' and current_path.exists():
        with current_path.open(newline='') as stream:
            current = {row['score_path']: row for row in csv.DictReader(stream)}
        if len(current) != 400:
            raise ValueError('Expected 400 distinct current long-horizon scores')
    review_path = ROOT / 'analysis/score-review/score-review.json'
    reviewed = {}
    if experiment != 'swe' and not current and review_path.exists():
        review = json.loads(review_path.read_text())
        reviewed = {row['original_score_path']: row for row in review['runs']}
        if len(reviewed) != 400:
            raise ValueError('Expected 400 distinct reviewed original scores')
    rows, records = [], []
    for mode, label in zip(config['modes'], labels, strict=True):
        selected = []
        for case_id in config['case_ids']:
            for repeat in range(1, config['repeat'] + 1):
                directory = f'{batch}/{case_id}/{mode["id"]}/repeat-{repeat}'
                score_path = f'{directory}/evaluation/score.json'
                original_score_path = score_path
                if current:
                    match = current.get(score_path)
                    if match is None:
                        raise ValueError(f'Current evaluation index is missing: {score_path}')
                    for source in ('score', 'collected', 'scoring'):
                        if digest(match[source + '_path']) != match[source + '_sha256']:
                            raise ValueError(f'Current evaluation hash mismatch: {match[source + "_path"]}')
                if reviewed:
                    match = reviewed.get(score_path)
                    if match is None or digest(score_path) != match['original_score_sha256']:
                        raise ValueError(f'Score review does not match the original input: {score_path}')
                    score_path = match['score_path']
                    if digest(score_path) != match['score_sha256']:
                        raise ValueError(f'Reviewed score hash mismatch: {score_path}')
                score = load(score_path)
                identity = score['run']
                if (identity['case_id'], identity['mode'], identity['repeat']) != (case_id, mode['id'], repeat):
                    raise ValueError(f'Run identity mismatch: {score_path}')
                record = dict(experiment=experiment, case_id=case_id, mode=mode['id'],
                              repeat=repeat, run_id=identity['run_id'], score_path=score_path,
                              score_sha256=digest(score_path),
                              collected_path=f'{directory}/collection/collected.json')
                if current:
                    record['evaluation_record_index_path'] = 'analysis/evaluation-records/run-index.csv'
                if reviewed:
                    record.update(original_score_path=original_score_path,
                                  original_score_sha256=digest(original_score_path),
                                  score_review_path='analysis/score-review/score-review.json')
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
                    record.update(cd_completion(score))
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
                       unknown=sum(record['reliable'] is None for record in selected),
                       cd_completed=sum(record['cd_completed'] for record in selected),
                       cd_completion_rate=100 * case_average(selected, 'cd_completed'))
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


def manuscript_tables(experiments, records):
    output = generate_tables(experiments, records)
    studies = {row['id']: row for row in experiments}

    def nonfloating(caption, label, columns, headers, rows):
        rendered = table(caption, label, columns, headers, rows)
        return (rendered.replace('\\begin{table}[tbp]', '\\noindent\\begin{minipage}{\\linewidth}')
                .replace('\\end{table}', '\\end{minipage}').replace('\\caption{', '\\captionof{table}{')
                .replace('{\\tabcolsep}{4pt}', '{\\tabcolsep}{3pt}'))

    metrics = [('requirement_score', 'Req. (/25)'), ('stage_score', 'Stage (/50)'),
               ('order_score', 'Order (/25)'), ('score', 'Total (/100)')]
    for experiment, prefix, headers, labels in [
        ('effect', 'main', ['Metric', 'Harness', 'Skill', 'TRAE', 'CodeFlow'],
         ['Harness', 'Skill', 'TRAE', 'CodeFlow']),
        ('ablation', 'ablation', ['Metric', 'Full', 'No O/C', 'Summary', 'No WF'],
         ['Full', 'No O/C', 'Summary', 'No WF']),
    ]:
        rows = studies[experiment]['rows']
        quality_rows = [[label, *[f'{row[field]:.2f}' for row in rows]] for field, label in metrics]
        quality_caption = ('Mean component scores (50 runs per method/configuration). Components sum to the total; '
                           'all values are points, not percentages.')
        if experiment == 'effect':
            quality_rows.append(['CD compl. (\\%)', *[f'{row["cd_completion_rate"]:.2f}' for row in rows]])
            quality_caption = ('Mean long-horizon scores and final CD completion rates (50 runs per method). '
                               'Component scores are points; CD completion is the percentage of runs with '
                               'a successful final release before the evaluation deadline.')
        output[prefix + '-results.tex'] = nonfloating(
            quality_caption, 'tab:' + prefix + '-results', 'lrrrr', headers, quality_rows)
        fields = [('tokens_m', 'Tokens (M)'), ('hours', 'Time (h)')]
        if experiment == 'ablation':
            fields.append(('nodes', 'Nodes'))
        output[prefix + '-cost.tex'] = nonfloating(
            'Mean execution cost over 50 runs per method/configuration. Tokens and time include '
            'correction and waiting.' + (' Nodes count started Steps once across retries.' if experiment == 'ablation' else ''),
            'tab:' + prefix + '-cost', 'l' + 'r' * len(fields), ['Configuration' if experiment == 'ablation'
            else 'Method', *[label for field, label in fields]],
            [[label, *[f'{row[field]:.2f}' for field, header in fields]] for label, row in zip(labels, rows)])
        appendix_headers = ['Method/config.', 'Req.', 'Stage', 'Order', 'Total']
        appendix_rows = [[label, *[f'{row[field]:.2f}' for field, heading in metrics]]
                         for label, row in zip(labels, rows)]
        if experiment == 'effect':
            appendix_headers.append('CD (\\%)')
            for values, row in zip(appendix_rows, rows):
                values.append(f'{row["cd_completion_rate"]:.2f}')
        output[experiment + '-quality.tex'] = '\\par\\medskip\n' + nonfloating(
            'Mean component scores: requirement /25, stage /50, order /25, and total /100. '
            'Abbreviations match the corresponding main-text tables.'
            + (' CD is the final-release completion percentage.' if experiment == 'effect' else ''),
            'tab:' + experiment + '-quality', 'l' + 'r' * (len(appendix_headers) - 1),
            appendix_headers, appendix_rows) + '\\par\\medskip\n'
        output[experiment + '-outcomes.tex'] = '\\par\\medskip\n' + nonfloating(
            'Mean execution cost over 50 runs per method/configuration; accounting follows the main text.',
            'tab:' + experiment + '-outcomes', 'l' + 'r' * len(fields),
            ['Method/config.', *[label for field, label in fields]],
            [[label, *[f'{row[field]:.2f}' for field, heading in fields]]
             for label, row in zip(labels, rows)]) + '\\par\\medskip\n'
    for name in ['swe-results', 'swe-cost']:
        output[name + '.tex'] = (output[name + '.tex']
            .replace('\\begin{table}[tbp]', '\\noindent\\begin{minipage}{\\linewidth}')
            .replace('\\end{table}', '\\end{minipage}').replace('\\caption{', '\\captionof{table}{')
            .replace('{\\tabcolsep}{4pt}', '{\\tabcolsep}{3pt}'))
    output['case-manifest.tex'] = output['case-manifest.tex'].replace('\\begin{table*}[tbp]', '\\begin{table*}[!t]')
    observations_path = ROOT / 'analysis/evaluation-records/runtime-observations.csv'
    if observations_path.exists():
        with observations_path.open(newline='') as stream:
            observations = list(csv.DictReader(stream))
        feedback_rows = []
        for label, method in zip(['Full', 'No O/C', 'Summary', 'No WF'], studies['ablation']['rows'], strict=True):
            selected = [row for row in observations if row['experiment'] == 'ablation' and row['mode'] == method['mode']]
            if len(selected) != 50:
                raise ValueError('Expected 50 runtime observations per ablation configuration')
            if all(row['coverage'] == 'not_applicable' for row in selected):
                feedback_rows.append([label, '--', '--'])
            else:
                if any(row['coverage'] != 'complete' for row in selected):
                    raise ValueError('Completion diagnostics require the verified root-event audit')
                feedback_rows.append([label,
                                      sum(int(row['recorded_events']) for row in selected),
                                      sum(int(row['runs_with_events']) for row in selected)])
        output['runtime-observations.tex'] = nonfloating(
            'Completion interceptions in the ablation (50 runs per configuration). Interceptions count '
            'end proposals redirected to continued execution or a user-wait state; Runs counts runs with '
            'at least one interception. No O/C disables the mechanism.', 'tab:runtime-observations',
            'lrr', ['Config.', 'Interceptions', '\\shortstack{Runs with\\\\interception}'], feedback_rows)
    return output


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
    summary = dict(source=('Current evidence-reviewed scores and collections; original versions retained; no new model calls'
                          if (ROOT / 'analysis/evaluation-records/run-index.csv').exists() else
                          'Evidence-reviewed scores; originals and per-run corrections retained; no new model calls'
                          if (ROOT / 'analysis/score-review/score-review.json').exists() else
                          'Existing scores only; no new model calls or rescoring'),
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
    cd_rows = [{key: record[key] for key in ('experiment', 'case_id', 'mode', 'repeat', 'run_id',
               'cd_completed', 'cd_stage_verdict', 'cd_completion_verdict', 'cd_attempt_ids',
               'cd_score_pointer', 'cd_completion_pointer', 'score_path', 'score_sha256',
               'collected_path', 'collected_sha256', 'scoring_path', 'scoring_sha256')}
               for record in records if record['experiment'] == 'effect']
    write_csv(OUTPUT / 'cd-completion.csv', cd_rows)
    generated = manuscript_tables(experiments, records)
    for directory in [OUTPUT / 'tables', *([args.latex_dir] if args.latex_dir else [])]:
        directory.mkdir(parents=True, exist_ok=True)
        for name, content in generated.items():
            (directory / name).write_text(content)
    source_paths = ['paper_artifacts/build_tables.py', 'analysis/evaluation-records/run-index.csv',
                    'analysis/evaluation-records/results.json', 'analysis/evaluation-records/runtime-observations.csv',
                    'analysis/evidence-adjudication/facts-pass-8/adjudication.json',
                    'analysis/evidence-adjudication/record-promotion/promotion.json']
    for relative in ['analysis/audit_completion_logs.py', 'analysis/completion-review/audit.json',
                     'analysis/completion-review/corrections.json']:
        if (ROOT / relative).exists():
            source_paths.append(relative)
    artifact_paths = ['paper_artifacts/' + name for name in
                      ['paper-results.json', 'run-index.csv', 'case-scores.csv', 'stage-scores.csv',
                       'node-counts.csv', 'cd-completion.csv']]
    artifact_paths.extend('paper_artifacts/tables/' + name for name in generated)
    revision_path = ROOT / 'analysis/evaluation-records/publication-revisions.json'
    source_revisions = []
    if revision_path.exists():
        source_paths.append('analysis/evaluation-records/publication-revisions.json')
        for record in json.loads(revision_path.read_text())['records']:
            source_paths.append(record['public_previous_copy_path'])
            source_revisions.append(dict(record, current_sha256=digest(record['path'])))
    publication = dict(schema_version=1, record_revision='facts-pass-8', formal_runs=len(records),
                       cd_completion_definition='Successful final CD business result for the required artifact '
                       'observed before the evaluation deadline; not all-contract completion or partial-credit score.',
                       cd_denominator_per_method=50,
                       derived_source_revisions=source_revisions,
                       source_sha256={path: digest(path) for path in source_paths if (ROOT / path).exists()},
                       artifact_sha256={path: digest(path) for path in artifact_paths})
    (OUTPUT / 'publication.json').write_text(json.dumps(publication, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(dict(runs=len(records), tables=len(generated), experiments=3,
                          case_score_rows=len(cases), stage_score_rows=len(stages), node_count_rows=len(nodes))))


if __name__ == '__main__':
    main()
