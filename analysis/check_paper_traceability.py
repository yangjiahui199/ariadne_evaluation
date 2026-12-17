"""Check published paper values and their local evidence links without writes."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

from check_run_scripts_release import file_digest, safe_path
from evaluation_record_versions import promotion_records, resolve_version


ROOT = Path(__file__).resolve().parents[1]


def without_hashes(value):
    if isinstance(value, dict):
        return {key: without_hashes(item) for key, item in value.items()
                if not key.endswith('sha256')}
    if isinstance(value, list):
        return [without_hashes(item) for item in value]
    if isinstance(value, str) and value.startswith(('[', '{')):
        try:
            return without_hashes(json.loads(value))
        except ValueError:
            pass
    return value


def metric_digest(location):
    if location.suffix == '.tex':
        return file_digest(location)
    if location.suffix == '.csv':
        with location.open(newline='') as stream:
            values = list(csv.DictReader(stream))
    else:
        values = json.loads(location.read_text())
    content = json.dumps(without_hashes(values), sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(content).hexdigest()


def check_current(repo, publication):
    for group in ('source_sha256', 'artifact_sha256'):
        for relative, expected in publication[group].items():
            if file_digest(safe_path(repo, relative)) != expected:
                raise ValueError('Current publication hash mismatch: ' + relative)
    sys.path.insert(0, str(repo / 'paper_artifacts'))
    import build_tables
    build_tables.ROOT = repo
    experiments, records = [], []
    for plan in build_tables.PLANS:
        experiment, selected = build_tables.read_plan(plan)
        experiments.append(experiment)
        records.extend(selected)
    summary = json.loads((repo / 'paper_artifacts/paper-results.json').read_text())
    if summary['experiments'] != experiments or len(records) != 610:
        raise ValueError('Current summary differs from actual run records')
    generated = build_tables.manuscript_tables(experiments, records)
    for name, content in generated.items():
        if (repo / 'paper_artifacts/tables' / name).read_text() != content:
            raise ValueError('Current table cannot be reproduced: ' + name)

    def verify_rows(relative, expected):
        with (repo / relative).open(newline='') as stream:
            actual = list(csv.DictReader(stream))
        if len(actual) != len(expected):
            raise ValueError('Current index row count differs: ' + relative)
        for actual_row, expected_row in zip(actual, expected, strict=True):
            for field, value in expected_row.items():
                if actual_row.get(field) != ('' if value is None else str(value)):
                    raise ValueError('Current index value differs: ' + relative + ':' + field)
        return actual

    verify_rows('paper_artifacts/run-index.csv', records)
    cases = verify_rows('paper_artifacts/case-scores.csv', build_tables.case_score_rows(experiments, records))
    stages = verify_rows('paper_artifacts/stage-scores.csv', build_tables.stage_score_rows(records))
    nodes = verify_rows('paper_artifacts/node-counts.csv', build_tables.node_count_rows(records))
    effect_records = [record for record in records if record['experiment'] == 'effect']
    cd_fields = ('experiment', 'case_id', 'mode', 'repeat', 'run_id', 'cd_completed',
                 'cd_stage_verdict', 'cd_completion_verdict', 'cd_attempt_ids', 'cd_score_pointer',
                 'cd_completion_pointer', 'score_path', 'score_sha256', 'collected_path',
                 'collected_sha256', 'scoring_path', 'scoring_sha256')
    releases = verify_rows('paper_artifacts/cd-completion.csv',
                          [{field: record[field] for field in cd_fields} for record in effect_records])
    if len(releases) != 200 or publication['cd_denominator_per_method'] != 50:
        raise ValueError('Unexpected CD completion denominator')
    with (repo / 'analysis/evaluation-records/runtime-observations.csv').open(newline='') as stream:
        observations = list(csv.DictReader(stream))
    for row in observations:
        if file_digest(safe_path(repo, row['collected_path'])) != row['collected_sha256']:
            raise ValueError('Current runtime observation differs from its collection')
    if len(observations) != 400:
        raise ValueError('Unexpected current runtime observation count')
    return dict(status='passed', scope='Current published evaluation records and reproducible paper tables',
                record_revision=publication['record_revision'], formal_runs=len(records),
                experiments=dict(Counter(record['experiment'] for record in records)),
                metric_files=len(publication['artifact_sha256']), tables=len(generated),
                case_rows=len(cases), stage_pointers=len(stages), node_rows=len(nodes),
                runtime_rows=len(observations), cd_observations=len(releases),
                cd_completion={row['mode']: dict(completed=row['cd_completed'], runs=row['runs'],
                               percent=row['cd_completion_rate']) for row in experiments[0]['rows']})


def check(repo):
    publication_path = repo / 'paper_artifacts/publication.json'
    if publication_path.exists():
        return check_current(repo, json.loads(publication_path.read_text()))
    manifest = json.loads((repo / 'analysis/privacy-release.json').read_text())
    review_path = repo / 'analysis/score-review/paper-artifacts.json'
    reviewed = json.loads(review_path.read_text()) if review_path.exists() else None
    for relative, expected in manifest['metric_invariants'].items():
        baseline = ('analysis/score-review/previous-paper-artifacts/' + relative) if reviewed else relative
        if metric_digest(safe_path(repo, baseline)) != expected:
            raise ValueError('Original paper value changed: ' + relative)
        if reviewed and file_digest(safe_path(repo, relative)) != reviewed['current_file_sha256'][relative]:
            raise ValueError('Reviewed paper artifact differs: ' + relative)
    cache = {}
    versions = promotion_records(repo)

    def verify(relative, expected):
        if not relative or not expected:
            return
        key = (relative, expected)
        if key not in cache:
            cache[key] = file_digest(resolve_version(repo, relative, expected, versions))
        if cache[key] != expected:
            raise ValueError('Published evidence hash mismatch: ' + relative)

    def rows(relative):
        with (repo / relative).open(newline='') as stream:
            return list(csv.DictReader(stream))

    runs = rows('paper_artifacts/run-index.csv')
    identities = {(row['experiment'], row['case_id'], row['mode'], row['repeat']) for row in runs}
    counts = Counter(row['experiment'] for row in runs)
    if len(identities) != 610 or counts != {'effect': 200, 'ablation': 200, 'swe': 210}:
        raise ValueError('Formal run identity set changed')
    for row in runs:
        for source in ('score', 'collected', 'scoring'):
            verify(row.get(source + '_path'), row.get(source + '_sha256'))
        verify(row.get('original_score_path'), row.get('original_score_sha256'))
    corrections = None
    if reviewed:
        verify('analysis/score-review/score-review.json', reviewed['score_review_sha256'])
        corrections = json.loads((repo / 'analysis/score-review/score-review.json').read_text())
        if corrections['checked_runs'] != 400 or corrections['reviewed_passed_runs'] != 400:
            raise ValueError('Incomplete scoring review')
        verify('run_scripts/evaluator/check_score.py', corrections['checker_source_sha256'])
        verify('run_scripts/collector/platform_observations.py', corrections['native_reader_source_sha256'])
        for record in corrections['runs']:
            for source in ('original_score', 'score', 'collected', 'scoring', 'score_schema'):
                verify(record[source + '_path'], record[source + '_sha256'])
            for relative, expected in record['additional_source_hashes'].items():
                verify(relative, expected)
        for record in reviewed['protected_changes']:
            verify(record['original_copy_path'], record['original_sha256'])
            verify(record['path'], record['reviewed_sha256'])
    stage_rows = rows('paper_artifacts/stage-scores.csv')
    scores = {}
    for row in stage_rows:
        verify(row['score_path'], row['score_sha256'])
        verify(row['collected_path'], row['collected_sha256'])
        if row['score_path'] not in scores:
            scores[row['score_path']] = json.loads(resolve_version(repo, row['score_path'], row['score_sha256'], versions).read_text())
        stage = scores[row['score_path']]
        for component in row['score_pointer'].strip('/').split('/'):
            component = component.replace('~1', '/').replace('~0', '~')
            stage = stage[int(component)] if isinstance(stage, list) else stage[component]
        if (float(row['points']) != stage['points'] or float(row['max_points']) != stage['max_points']
                or json.loads(row['attempt_ids']) != stage['attempt_ids']):
            raise ValueError('Stage evidence pointer differs from reported values')
    nodes = rows('paper_artifacts/node-counts.csv')
    for row in nodes:
        verify(row['step_index_path'], row['step_index_sha256'])
        verify(row['step_index_meta_path'], row['step_index_meta_sha256'])
    observations = rows('analysis/runtime-observations.csv')
    for row in observations:
        verify(row['collected_path'], row['collected_sha256'])
    if len(nodes) != 200 or len(observations) != 400:
        raise ValueError('Node or runtime evidence row count changed')
    return {'status': 'passed', 'formal_runs': len(runs), 'experiments': dict(counts),
            'scope': 'Frozen paper revision with preserved historical evidence; not current evaluation results.' if versions else 'Current published evidence',
            'metric_files': len(manifest['metric_invariants']), 'stage_pointers': len(stage_rows),
            'node_rows': len(nodes), 'runtime_rows': len(observations), 'source_hashes': len(cache),
            'rescored_runs': (sum(row['original_scores'] != row['reviewed_scores'] for row in corrections['runs'])
                              if corrections else 0),
            'reviewed_runs': corrections['checked_runs'] if corrections else 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, default=ROOT)
    parser.add_argument('--check', action='store_true')
    arguments = parser.parse_args()
    try:
        print(json.dumps(check(arguments.repo.resolve())))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, str(error) + '\n')


if __name__ == '__main__':
    main()
