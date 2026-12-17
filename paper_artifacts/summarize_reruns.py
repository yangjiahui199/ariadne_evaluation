import argparse
import csv
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from statistics import mean
import sys


LABELS = {
    'effect': {'ariadne_traex': 'Harness', 'traex_skill': 'Workflow Skill',
               'native_traex': 'Native TRAE', 'code_traex': 'CodeFlow'},
    'ablation': {'ariadne_full': 'Full', 'ariadne_no_objective_completion': 'No O/C',
                 'ariadne_summary_only_context': 'Summary', 'ariadne_skill_only': 'No WF'},
    'swe': {'ariadne_traex': 'Harness', 'native_traex': 'Native TRAE'},
}
COMPONENTS = [('requirement_score', 'requirements', 25),
              ('stage_score', 'stages', 50), ('order_score', 'order', 25)]


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', value):
        raise ValueError('Invalid case, mode, or batch identifier')
    return value


def number(value, field, optional=False):
    if optional and value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f'Invalid nonnegative numeric field: {field}')
    return value


def signed_json(filename, root):
    if not filename.resolve().is_relative_to(root) or not filename.is_file():
        raise ValueError(f'Missing or out-of-scope evidence: {filename.name}')
    content = filename.read_bytes()
    return json.loads(content), str(filename.relative_to(root)), sha256(content).hexdigest()


def case_average(records, field):
    groups = defaultdict(list)
    for record in records:
        groups[record['case_id']].append(number(record[field], field))
    if not groups:
        raise ValueError('Cannot average an empty run set')
    return mean(mean(values) for values in groups.values())


def components(scores):
    values = {}
    for field, source, maximum in COMPONENTS:
        value = number(scores[source], source)
        if value > maximum or number(scores['max_' + source], 'max_' + source) != maximum:
            raise ValueError(f'Invalid component budget: {source}')
        values[field] = value
    total = number(scores['total'], 'total')
    if not math.isclose(math.fsum(values.values()), total, abs_tol=1e-9):
        raise ValueError('Component scores do not sum to the total')
    if number(scores['max_total'], 'max_total') != 100:
        raise ValueError('Expected a 100-point long-horizon rubric')
    if not math.isclose(number(scores['normalized_total'], 'normalized_total'), total, abs_tol=1e-9):
        raise ValueError('Normalized score differs from the component total')
    return dict(values, score=total)


def final_stage_completion(score):
    stages = [(delivery_index, stage_index, stage)
              for delivery_index, delivery in enumerate(score['deliveries'])
              for stage_index, stage in enumerate(delivery['stages']) if stage['id'] == 'cd']
    if len(stages) != 1:
        raise ValueError('Expected one required final CD stage')
    delivery_index, stage_index, stage = stages[0]
    dimensions = [(index, dimension) for index, dimension in enumerate(stage['dimensions'])
                  if dimension['id'] == 'completion']
    if len(dimensions) != 1:
        raise ValueError('Expected one final-stage completion verdict')
    dimension_index, dimension = dimensions[0]
    if dimension['verdict'] not in ['passed', 'failed', 'incomplete', 'unknown']:
        raise ValueError('Invalid final-stage completion verdict')
    return dict(cd_completed=int(dimension['verdict'] == 'passed'),
                cd_completion_verdict=dimension['verdict'],
                cd_completion_pointer=f'/deliveries/{delivery_index}/stages/{stage_index}/dimensions/{dimension_index}')


def started_nodes(directory, batch):
    archive = directory / 'evidences/ariadne/sessions'
    sessions = sorted(path for path in archive.glob('*') if path.is_dir())
    if not sessions:
        raise ValueError('Missing Ariadne Step/Attempt evidence for ablation cost')
    sources = []
    for session in sessions:
        session_data, session_path, session_hash = signed_json(session / 'session.json', batch)
        identity = session_data['session_id']
        metadata, metadata_path, metadata_hash = signed_json(session / 'steps_index.meta.json', batch)
        index = session / 'steps_index.jsonl'
        if not index.resolve().is_relative_to(batch) or not index.is_file():
            raise ValueError('Missing or out-of-scope Step index')
        content = index.read_bytes()
        entries = [json.loads(line) for line in content.splitlines() if line.strip()]
        step_ids = {entry['step_id'] for entry in entries}
        if len(entries) != metadata['indexed_step_count'] or len(step_ids) != len(entries):
            raise ValueError('Incomplete or duplicate Step index')
        if step_ids != {path.stem for path in (session / 'steps').glob('*.json')}:
            raise ValueError('Step index differs from the archived snapshots')
        count, attempts = 0, 0
        snapshots = []
        for entry in entries:
            step_id = identifier(entry['step_id'])
            step, step_path, step_hash = signed_json(session / 'steps' / (step_id + '.json'), batch)
            snapshots.append(dict(path=step_path, sha256=step_hash))
            if (step['step_id'], step['session_id'], step['node_ref']) != (step_id, identity, entry['node_ref']):
                raise ValueError('Step identity mismatch')
            if len(set(step['attempt_ids'])) != len(step['attempt_ids']):
                raise ValueError('Duplicate Attempt identity')
            started = 0
            for attempt_id in step['attempt_ids']:
                attempt_id = identifier(attempt_id)
                attempt, attempt_path, attempt_hash = signed_json(session / 'attempts' / attempt_id / 'attempt.json', batch)
                snapshots.append(dict(path=attempt_path, sha256=attempt_hash))
                if (attempt['attempt_id'], attempt['step_id'], attempt['session_id']) != (attempt_id, step_id, identity):
                    raise ValueError('Attempt identity mismatch')
                if attempt.get('started_at'):
                    datetime.fromisoformat(attempt['started_at'])
                    started += 1
            count += int(started > 0)
            attempts += started
        sources.append(dict(node_count=count, started_attempts=attempts, indexed_steps=len(entries),
                            session_path=session_path, session_sha256=session_hash, snapshot_hashes=snapshots,
                            step_index_path=str(index.relative_to(batch)), step_index_sha256=sha256(content).hexdigest(),
                            step_index_meta_path=metadata_path, step_index_meta_sha256=metadata_hash))
    return sum(source['node_count'] for source in sources), sources


def read_record(repository, study, batch, case_id, mode, repeat):
    directory = batch / case_id / mode / f'repeat-{repeat}'
    score, score_path, score_hash = signed_json(directory / 'evaluation/score.json', batch)
    collected, collected_path, collected_hash = signed_json(directory / 'collection/collected.json', batch)
    expected = (case_id, mode, repeat)
    for identity in [score['run'], collected['run']]:
        if (identity['case_id'], identity['mode'], identity['repeat']) != expected:
            raise ValueError(f'Run identity mismatch: {score_path}')
    scoring = directory / 'case_snapshot/evaluation/scoring.json'
    scoring_root = batch
    if study == 'swe' and not scoring.is_file():
        scoring = repository / 'swe-bench-verified-cases/benchmark_cases' / case_id / 'evaluation/scoring.json'
        scoring_root = repository
    _, scoring_path, scoring_hash = signed_json(scoring, scoring_root)
    record = dict(case_id=case_id, mode=mode, repeat=repeat, score_path=score_path,
                  score_sha256=score_hash, collected_path=collected_path, collected_sha256=collected_hash,
                  scoring_path=scoring_path, scoring_sha256=scoring_hash,
                  scoring_root='batch' if scoring_root == batch else 'repository')
    metrics = score['metrics']
    if study == 'swe':
        if score['schema_version'] != 'swebench.score/v1' or not isinstance(metrics['resolved'], bool):
            raise ValueError('Expected native SWE-bench resolved grading')
        if metrics['infra_failure'] is not None and not isinstance(metrics['infra_failure'], bool):
            raise ValueError('Invalid infrastructure verdict')
        if metrics['resolved'] and metrics['infra_failure']:
            raise ValueError('Resolved run has an infrastructure-failure verdict')
        identity = score['run']
        elapsed = (datetime.fromisoformat(identity['ended_at']) - datetime.fromisoformat(identity['started_at'])).total_seconds()
        record.update(resolved=metrics['resolved'], infra_failure=metrics['infra_failure'],
                      tokens=number(metrics['model_usage'].get('total_tokens'), 'tokens', optional=True),
                      usage_coverage=metrics['model_usage']['coverage'], wall_seconds=number(elapsed, 'elapsed'))
    else:
        if score['schema_version'] != 6:
            raise ValueError('Expected long-horizon score schema 6')
        record.update(components(score['scores']))
        record.update(final_stage_completion(score))
        record.update(tokens=number(metrics.get('total_tokens'), 'tokens', optional=True),
                      tokens_complete=metrics.get('token_usage_complete') is True,
                      wall_seconds=number(metrics.get('wall_time_seconds'), 'wall time', optional=True))
        if study == 'ablation':
            record['node_count'], record['node_count_sources'] = started_nodes(directory, batch)
    return record


def summarize(repository, study, batch, config_path):
    repository, batch, config_path = repository.resolve(), batch.resolve(), config_path.resolve()
    if study not in LABELS:
        raise ValueError('Unsupported study')
    config_bytes = config_path.read_bytes()
    config = json.loads(config_bytes)
    cases = [identifier(case_id) for case_id in config['case_ids']]
    modes = [identifier(mode['id']) for mode in config['modes']]
    repeat = config['repeat']
    if not cases or len(cases) != len(set(cases)) or not modes or len(modes) != len(set(modes)):
        raise ValueError('Case and mode lists must be nonempty and unique')
    if isinstance(repeat, bool) or not isinstance(repeat, int) or repeat < 1:
        raise ValueError('Repeat must be a positive integer')
    if any(mode not in LABELS[study] for mode in modes):
        raise ValueError('Mode does not belong to the selected study')
    metadata, _, metadata_hash = signed_json(batch / 'meta.json', batch)
    if metadata['batch_id'] != identifier(batch.name) or metadata['experiment_id'] != config['experiment_id']:
        raise ValueError('Batch metadata does not match the supplied configuration')
    records, rows = [], []
    for mode in modes:
        selected = [read_record(repository, study, batch, case_id, mode, iteration)
                    for case_id in cases for iteration in range(1, repeat + 1)]
        known_tokens = all(record['tokens'] is not None for record in selected)
        complete_tokens = study == 'swe' or all(record['tokens_complete'] for record in selected)
        row = dict(mode=mode, label=LABELS[study][mode], runs=len(selected),
                   hours=case_average(selected, 'wall_seconds') / 3600
                   if all(record['wall_seconds'] is not None for record in selected) else None,
                   tokens_m=case_average(selected, 'tokens') / 1000000 if known_tokens and complete_tokens else None)
        if study == 'swe':
            row.update(resolved=sum(record['resolved'] for record in selected),
                       resolved_rate=100 * sum(record['resolved'] for record in selected) / len(selected),
                       infra_failures=sum(record['infra_failure'] is True for record in selected),
                       token_coverage=', '.join(sorted({record['usage_coverage'] for record in selected})))
        else:
            row.update(score=case_average(selected, 'score'),
                       cd_completed=sum(record['cd_completed'] for record in selected),
                       cd_completion_rate=100 * case_average(selected, 'cd_completed'),
                       token_coverage='complete' if known_tokens and complete_tokens else 'incomplete')
            for field, _, _ in COMPONENTS:
                row[field] = case_average(selected, field)
            if study == 'ablation':
                row['nodes'] = case_average(selected, 'node_count')
        rows.append(row)
        records.extend(selected)
    return dict(schema_version='rerun-summary/v1', study=study, batch_name=batch.name,
                batch_meta_sha256=metadata_hash, config_name=config_path.name, config_sha256=sha256(config_bytes).hexdigest(),
                case_ids=cases, modes=modes, repeat=repeat, expected_runs=len(cases) * len(modes) * repeat,
                aggregation='Mean repeats within case, then equally weight all configured cases; no missing runs excluded.',
                source='Only the supplied batch, configuration, and rubric files; no published run index or model calls.',
                rows=rows, records=records)


def write_csv(filename, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    with filename.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows({key: json.dumps(value) if isinstance(value, (dict, list)) else value
                         for key, value in row.items()} for row in rows)


def format_value(value):
    return '--' if value is None else f'{value:.2f}'


def latex_table(caption, headers, rows):
    lines = [r'\begin{table}[tbp]', r'\centering', r'\small', r'\setlength{\tabcolsep}{4pt}',
             '\\caption{' + caption + '}', '\\begin{tabular}{l' + 'r' * (len(headers) - 1) + '}',
             r'\toprule', ' & '.join(headers) + r' \\', r'\midrule']
    lines.extend(' & '.join(row) + r' \\' for row in rows)
    return '\n'.join(lines + [r'\bottomrule', r'\end{tabular}', r'\end{table}', ''])


def write_summary(summary, output, repository, batch):
    output, repository, batch = output.resolve(), repository.resolve(), batch.resolve()
    if output.exists() or output.is_relative_to(batch):
        raise ValueError('Output must be a new directory outside the input batch')
    if output.is_relative_to(repository) and not output.is_relative_to(repository / 'reproduction-results'):
        raise ValueError('Use reproduction-results/ or a directory outside the repository; published files are protected')
    output.mkdir(parents=True, exist_ok=False)
    (output / 'tables').mkdir()
    (output / 'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n')
    write_csv(output / 'summary.csv', summary['rows'])
    write_csv(output / 'run-index.csv', summary['records'])
    case_rows = []
    for case_id in summary['case_ids']:
        for row in summary['rows']:
            selected = [record for record in summary['records'] if record['case_id'] == case_id and record['mode'] == row['mode']]
            field = 'resolved' if summary['study'] == 'swe' else 'score'
            case_rows.append(dict(case_id=case_id, mode=row['mode'], repeats=len(selected),
                                  resolved=sum(record[field] for record in selected)) if field == 'resolved' else
                             dict(case_id=case_id, mode=row['mode'], repeats=len(selected), score=case_average(selected, field)))
    write_csv(output / 'case-scores.csv', case_rows)
    rows = summary['rows']
    if summary['study'] == 'swe':
        headers = ['Method', 'Resolved / runs', 'Resolved (\\%)']
        quality = [[row['label'], f'{row["resolved"]}/{row["runs"]}', format_value(row['resolved_rate'])] for row in rows]
    else:
        headers = ['Method', 'Req. /25', 'Stage /50', 'Order /25', 'Total /100']
        quality = [[row['label'], *[format_value(row[field]) for field, _, _ in COMPONENTS], format_value(row['score'])] for row in rows]
        if summary['study'] == 'effect':
            headers.append('Compl. (\\%)')
            for cells, row in zip(quality, rows):
                cells.append(format_value(row['cd_completion_rate']))
    caption = 'Independent rerun outcomes. Completion requires successful execution of the required final stage.'
    if summary['study'] == 'swe':
        caption = 'Independent SWE-bench rerun outcomes under native resolved grading.'
    (output / 'tables/quality.tex').write_text(latex_table(caption, headers, quality))
    headers = ['Method', 'Observed tokens (M)' if summary['study'] == 'swe' else 'Tokens (M)', 'Time (h)']
    costs = [[row['label'], format_value(row['tokens_m']), format_value(row['hours'])] for row in rows]
    if summary['study'] == 'ablation':
        headers.append('Nodes')
        for cells, row in zip(costs, rows):
            cells.append(format_value(row['nodes']))
    (output / 'tables/cost.tex').write_text(latex_table('Independent rerun costs. Missing or incomplete cost values are not imputed.', headers, costs))
    (output / 'README.md').write_text(
        '# Independent rerun summary\n\n'
        'These files summarize only the supplied new batch, not the paper\'s frozen publication index.\n'
        'summary.csv and tables/ give aggregate results; case-scores.csv retains case means.\n'
        'run-index.csv gives per-run metrics, rubric paths, score/collection hashes and Node evidence.\n'
        'Paths are relative to the input batch, except scoring_root=repository. Configuration and batch metadata are fingerprinted, not copied.\n'
        'All configured runs are required. Incomplete token ledgers produce null/-- costs, not excluded tasks.\n'
        'SWE token values preserve their observed coverage; native resolved grading is unchanged.\n'
        'No model is invoked and no source score is modified. Do not replace the paper\'s published artifacts with these outputs.\n')
    manifest = {str(path.relative_to(output)): sha256(path.read_bytes()).hexdigest()
                for path in sorted(output.rglob('*')) if path.is_file()}
    (output / 'manifest.json').write_text(json.dumps(dict(schema_version='rerun-release/v1', files=manifest), indent=2) + '\n')
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(description='Summarize a new scored batch without models or changes to published results.')
    parser.add_argument('--repository', type=Path, required=True, help='Public evaluation checkout; protected publication files remain read-only.')
    parser.add_argument('--study', choices=sorted(LABELS), required=True)
    parser.add_argument('--batch', type=Path, required=True, help='Completed and scored batch directory.')
    parser.add_argument('--config', type=Path, required=True, help='The experiment.json used by this batch.')
    parser.add_argument('--output', type=Path, required=True, help='Fresh output directory; never overwritten.')
    arguments = parser.parse_args(argv)
    try:
        summary = summarize(arguments.repository, arguments.study, arguments.batch, arguments.config)
        output = write_summary(summary, arguments.output, arguments.repository, arguments.batch)
        print(json.dumps(dict(status='written', study=arguments.study, runs=summary['expected_runs'], output=str(output))))
        return 0
    except (ValueError, KeyError, TypeError, OSError) as error:
        print(f'error: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
