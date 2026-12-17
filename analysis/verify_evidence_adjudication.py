"""Read-only checks for the local adjudication and its untouched original inputs."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis.adjudicate_unknown_scores import unknown_counts
from analysis.evaluation_record_versions import promotion_records, resolve_version
from jsonschema.validators import validator_for
from run_scripts.evaluator import check_score as checker


def verify(relative):
    manifest = checker.load(ROOT / relative)
    source = checker.load(ROOT / manifest['source_manifest_path'])
    source_rows = checker.indexed(source['runs'], 'run_id')
    versions = promotion_records(ROOT)
    checks, counts, transitions, methods, fingerprints = Counter(), Counter(), Counter(), {}, {}

    def file_hash(path, expected, category):
        file = resolve_version(ROOT, path, expected, versions)
        if not file.is_relative_to(ROOT) or not file.is_file():
            raise ValueError('Missing or external evidence: ' + path)
        key = (path, expected)
        observed = fingerprints.get(key)
        if observed is None:
            observed = hashlib.sha256(file.read_bytes()).hexdigest()
            fingerprints[key] = observed
        if observed != expected:
            raise ValueError('Evidence hash mismatch: ' + path)
        checks[category] += 1

    file_hash(manifest['source_manifest_path'], manifest['source_manifest_sha256'], 'base_manifest')
    for field, path in [('adjudication_script_sha256','analysis/adjudicate_unknown_scores.py'),
                        ('checker_source_sha256','run_scripts/evaluator/check_score.py'),
                        ('native_wait_reader_sha256','run_scripts/collector/wait_observations.py'),
                        ('fact_reader_sha256','analysis/fact_adjudication.py'),
                        ('native_observation_reader_sha256','run_scripts/collector/platform_observations.py'),
                        ('duration_guard_reader_sha256','analysis/guarded_duration.py')]:
        file_hash(path, manifest[field], 'reader_source')
    file_hash(manifest['fact_decisions_path'], manifest['fact_decisions_sha256'], 'fact_decisions')
    if len(manifest['runs']) != 400 or checker.indexed(manifest['runs'], 'run_id').keys() != source_rows.keys():
        raise ValueError('The original 400-run population changed')
    for row in manifest['runs']:
        original = source_rows[row['run_id']]
        for path_key, hash_key in [('original_score_path','original_score_sha256'),('collected_path','collected_sha256'),
                                  ('scoring_path','scoring_sha256'),('score_path','score_sha256'),
                                  ('score_schema_path','score_schema_sha256')]:
            file_hash(original[path_key], original[hash_key], 'unchanged_' + path_key)
        for path_key, hash_key in [('score_path','score_sha256'),('collected_path','collected_sha256')]:
            file_hash(row[path_key], row[hash_key], 'adjudicated_' + path_key)
        for path, expected in row['adjudication_source_hashes'].items():
            file_hash(path, expected, 'original_evidence_reference')
        score, collected, config = (checker.load(ROOT / row[key]) for key in ('score_path','collected_path','scoring_path'))
        old_score, old_collection = (checker.load(resolve_version(ROOT, original[key], original[key.replace('_path', '_sha256')],
                                                                  versions)) for key in ('score_path','collected_path'))
        if any(collected[key] != old_collection[key] for key in ('run','messages','requirement_checks','model_usage','summary')):
            raise ValueError('A protected experiment fact changed: ' + row['run_id'])
        old_deliveries = checker.indexed(old_score['deliveries'], 'delivery_id')
        for delivery in score['deliveries']:
            old = old_deliveries[delivery['delivery_id']]
            if any(delivery[key] != old[key] for key in ('requirements','prohibitions','source_snapshot','artifact_id',
                                                        'window_opened_at','cutoff_at')):
                raise ValueError('A protected scoring input changed: ' + row['run_id'])
        score_schema = checker.load(ROOT / row['score_schema_path'])
        collected_schema = checker.load((ROOT / row['scoring_path']).parent / 'collected.schema.json')
        validator_for(score_schema)(score_schema).validate(score)
        validator_for(collected_schema)(collected_schema).validate(collected)
        checks['score_schema'] += 1
        checks['collected_schema'] += 1
        observed_unknown = dict(unknown_counts(score))
        if observed_unknown != row['unknown_leaf_counts'] or score['reliable_complete'] != row['reliable_complete']:
            raise ValueError('Manifest census diverges from actual scores')
        counts['runs'] += 1
        counts['runs_with_unknown_scoring_leaf'] += bool(observed_unknown)
        counts['unknown_scoring_leaves'] += sum(observed_unknown.values())
        counts['overall_unknown_runs'] += score['reliable_complete'] is None
        counts['confirmed_complete_runs'] += score['reliable_complete'] is True
        counts['confirmed_not_complete_runs'] += score['reliable_complete'] is False
        transitions[str(old_score['reliable_complete']) + ' -> ' + str(score['reliable_complete'])] += 1
        group = '/'.join(row['run_id'].split('/')[::2])
        method = methods.setdefault(group, Counter())
        method.update(runs=1, complete=score['reliable_complete'] is True,
                      not_complete=score['reliable_complete'] is False, overall_unknown=score['reliable_complete'] is None,
                      unknown_items=sum(observed_unknown.values()), unknown_runs=bool(observed_unknown))
    for key, value in counts.items():
        if manifest['summary'].get(key, 0) != value:
            raise ValueError('Summary count mismatch: ' + key)
    return dict(status='passed', manifest_path=relative, counts=dict(counts), checks=dict(checks),
                original_to_adjudicated_transitions=dict(transitions), methods={key:dict(value) for key,value in methods.items()},
                unique_verified_files=len(fingerprints))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest')
    args = parser.parse_args()
    print(json.dumps(verify(args.manifest), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
