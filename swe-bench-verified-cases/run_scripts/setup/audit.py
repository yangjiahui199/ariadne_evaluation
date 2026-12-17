#!/usr/bin/env python3
"""Verify the active dataset, local oracle evidence and a completed run batch."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from run_scripts.common import ROOT, RUNTIME, BenchmarkError, batch_path, case_ids, object_hash, read_json, read_batch_meta, sha256, utc, write_json
from run_scripts.official import grade, verify_sources
from run_scripts.profiles import profile
from run_scripts.setup.validate import valid_record


DEFAULT_EXPERIMENT = ROOT / 'run_scripts/expers/swe-bench-verified-repeat3/experiment.json'


def require(condition, message):
    if not condition:
        raise BenchmarkError(message)


def audit_selection():
    manifest = read_json(ROOT / 'manifest.json')
    source = RUNTIME / 'tmp/source.parquet'
    require(source.is_file() and sha256(source) == manifest['source']['source_sha256'], 'Pinned dataset parquet is missing or changed')
    sys.path.insert(0, str(RUNTIME / 'tools/python-tools'))
    import duckdb
    with duckdb.connect(':memory:') as db:
        result = db.execute('SELECT * EXCLUDE(file_row_number) FROM read_parquet(?, file_row_number=true) ORDER BY file_row_number', [str(source)])
        names = [column[0] for column in result.description]
        original = [dict(zip(names, row)) for row in result.fetchall()]
    pool = [json.loads(line) for line in (RUNTIME / 'dataset-pool.jsonl').read_text().splitlines()]
    require(len(original) == 500 and pool == original, 'Replacement pool differs from the pinned 500-case dataset')
    by_id = {row['instance_id']: row for row in original}
    positions = {row['instance_id']: number for number, row in enumerate(original)}
    ids = case_ids()
    expected = manifest['selection']['case_count']
    require(type(expected) is int and 0 < expected <= len(original), 'Manifest has no valid active case count')
    require(len(ids) == len(set(ids)) == expected, f'Active selection must have {expected} unique cases')
    require({path.stem for path in (ROOT / 'cases').glob('*.json')} == set(ids), 'Raw case files differ from the active selection')
    require({path.name for path in (ROOT / 'benchmark_cases').iterdir() if path.is_dir()} == set(ids), 'Local case definitions differ from the active selection')
    exported = [json.loads(line) for line in (ROOT / manifest['files']['jsonl']['path']).read_text().splitlines()]
    require([row['instance_id'] for row in exported] == ids, 'JSONL selection or order differs')
    require([row['instance_id'] for row in manifest['cases']] == ids, 'Manifest selection or order differs')
    require(manifest['selection']['source_row_indices'] == [positions[cid] for cid in ids], 'Manifest source positions differ')
    for item in manifest['files'].values():
        require(sha256(ROOT / item['path']) == item['sha256'], 'Export checksum differs: ' + item['path'])
    cases = []
    for cid, exported_row, entry in zip(ids, exported, manifest['cases']):
        row = read_json(ROOT / 'cases' / (cid + '.json'))
        require(row == exported_row == by_id[cid] and len(row) == 13, 'Original dataset fields differ: ' + cid)
        require(sha256(ROOT / entry['path']) == entry['sha256'] and entry['source_row_index'] == positions[cid], 'Raw case manifest differs: ' + cid)
        case = ROOT / 'benchmark_cases' / cid
        definition = read_json(case / 'case.json')
        environment = read_json(case / 'environment.json')
        rules = read_json(case / 'evaluation/scoring.json')
        require(definition['source_sha256'] == object_hash(row) and environment == profile(row), 'Local case inputs differ: ' + cid)
        require(rules['score_allocation'] == 'swebench_resolved' and rules['total_points'] == 100, 'Case uses another scoring policy: ' + cid)
        for kind in ['FAIL_TO_PASS', 'PASS_TO_PASS']:
            require(rules[kind] == json.loads(row[kind]), 'Official test requirements differ: ' + cid)
        record = valid_record(cid)
        require(record is not None, 'No current local baseline/reference validation: ' + cid)
        for phase, patch in [('baseline', ''), ('gold', row['patch'])]:
            actual = grade(row, environment, patch, ROOT / record[phase + '_log']['path'])
            require(actual == record[phase], 'Recorded oracle result differs from original logs: ' + cid)
        require(record['gold']['official_report']['resolved'], 'Reference repair is unresolved: ' + cid)
        baseline_status = record['baseline']['status_map']
        gold_status = record['gold']['status_map']
        result_file = RUNTIME / 'validation' / cid / 'result.json'
        cases.append({'case_id': cid, 'repo': row['repo'], 'python': environment['python'], 'status': 'passed',
                      'validation': {'path': str(result_file.relative_to(ROOT)), 'sha256': sha256(result_file)},
                      'baseline_log': record['baseline_log'], 'gold_log': record['gold_log'],
                      'baseline_unparsed_f2p': [name for name in rules['FAIL_TO_PASS'] if name not in baseline_status],
                      'gold_maintenance_nonpass': [{'test': name, 'status': gold_status[name]} for name in rules['PASS_TO_PASS']
                                                  if gold_status.get(name) in {'SKIPPED', 'XFAIL'}]})
    counts = dict(sorted(Counter(row['repo'] for row in exported).items()))
    require(counts == manifest['repository_counts'], 'Manifest repository counts differ')
    selected = read_json(DEFAULT_EXPERIMENT)['case_ids']
    require(selected and len(selected) == len(set(selected)) and set(selected) <= set(ids),
            'Experiment selection must be a unique subset of the active dataset')
    return {'case_count': len(ids), 'passed': len(cases), 'source': manifest['source'], 'repository_counts': counts,
            'replacements': manifest.get('replacements', []), 'cases': cases}


def audit_batch(batch_value):
    batch = batch_path(batch_value)
    meta = read_batch_meta(batch)
    config = meta['experiment']
    runs = []
    require(meta['status'] == 'finished', 'Batch runner has not finished')
    mode_ids = {mode if isinstance(mode, str) else mode['id'] for mode in config['modes']}
    require(bool(config['case_ids']) and type(config['repeat']) is int and config['repeat'] > 0,
            'Batch has no valid case/repeat plan')
    require(mode_ids and mode_ids <= {'ariadne_traex', 'native_traex'}, 'Batch has unsupported modes')
    expected = len(config['case_ids']) * len(config['modes']) * config['repeat']
    for cid in config['case_ids']:
        for mode in config['modes']:
            mode = mode if isinstance(mode, str) else mode['id']
            for number in range(1, config['repeat'] + 1):
                repeat = batch / cid / mode / f'repeat-{number}'
                required = ['result.json', 'finished.json', 'collection/collected.json', 'evaluation/score.json',
                            'collection/success.json', 'evaluation/success.json', 'case_snapshot/evaluation/scoring.json',
                            'case_snapshot/evaluation/raw_case.json', 'case_snapshot/environment.json']
                require(all((repeat / name).is_file() for name in required), 'Run has incomplete verification evidence: ' + str(repeat))
                result = read_json(repeat / 'result.json')
                finished = read_json(repeat / 'finished.json')
                facts = read_json(repeat / 'collection/collected.json')
                score = read_json(repeat / 'evaluation/score.json')
                collected = read_json(repeat / 'collection/success.json')
                scored = read_json(repeat / 'evaluation/success.json')
                require(result['status'] in {'finished', 'finished_with_errors'}, 'Run execution has no terminal candidate: ' + str(repeat))
                require(all(value == result['run_id'] for value in [finished['run_id'], facts['run']['run_id'], score['run']['run_id'], collected['run_id'], scored['run_id']]), 'Run identities differ')
                require(collected['sha256'] == sha256(repeat / 'collection/collected.json') and scored['sha256'] == sha256(repeat / 'evaluation/score.json'), 'Postprocessing checksum differs')
                for evidence in facts['evidences']:
                    path = ROOT / evidence['path']
                    require(path.is_file() and sha256(path) == evidence['sha256'], 'Original evidence differs')
                row = read_json(repeat / 'case_snapshot/evaluation/raw_case.json')
                environment = read_json(repeat / 'case_snapshot/environment.json')
                rules = read_json(repeat / 'case_snapshot/evaluation/scoring.json')
                require(row['instance_id'] == cid == result['case_id'] == facts['run']['case_id'], 'Run case identity differs')
                require(result['mode'] == mode == facts['run']['mode'] and result['repeat'] == number == facts['run']['repeat'], 'Run mode/repeat identity differs')
                require(result['source_sha256'] == object_hash(row), 'Run case snapshot differs')
                patch = ROOT / result['candidate']['path']
                require(patch.is_file() and sha256(patch) == result['candidate']['sha256'] == facts['candidate']['sha256'], 'Candidate differs')
                collection_signature = object_hash({'run': result['run_id'], 'candidate': result['candidate']['sha256'],
                                                   'row': row, 'environment': environment, 'rules': rules})
                require(facts['input_signature'] == collected['input_signature'] == collection_signature, 'Collection inputs differ')
                require(scored['input_signature'] == object_hash({'collection': sha256(repeat / 'collection/collected.json'), 'rules': rules}), 'Scoring inputs differ')
                tests = facts['tests']
                if tests.get('candidate_applied') and tests.get('log'):
                    actual = grade(row, environment, patch.read_text(), ROOT / tests['log']['path'])
                    report = actual['official_report']
                    require(actual['status_map'] == tests['status_map'], 'Original test interpretation differs')
                else:
                    report = tests['official_report']
                    require(not report.get('resolved'), 'Unverified candidate cannot be resolved')
                require(report == score['official_report'] == tests['official_report'], 'Official report differs')
                require(score['score'] == (100 if report['resolved'] else 0), 'Score differs from official resolution')
                runs.append({'case_id': cid, 'mode': mode, 'repeat': number, 'runner_status': result['status'],
                             'score': score['score'], 'resolved': report['resolved'],
                             'infra_failure': report.get('infra_failure', False),
                             'model': result['model'], 'session_id': result['turn']['session_id'],
                             'score_path': str((repeat / 'evaluation/score.json').relative_to(ROOT))})
    require(len(runs) == expected, 'Batch verification does not cover every planned run')
    return {'batch_id': meta['batch_id'], 'benchmark_runs': len(runs), 'planned_runs': expected,
            'case_count': len(config['case_ids']), 'repeat': config['repeat'], 'modes': sorted(mode_ids),
            'runner_errors': sum(row['runner_status'] != 'finished' for row in runs),
            'infra_failures': sum(row['infra_failure'] for row in runs), 'postprocess': meta.get('postprocess'), 'runs': runs}


def audit_smoke(batch_id):
    """Compatibility entry point; validation now follows the actual batch plan."""
    return audit_batch(batch_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch', nargs='?', help='实验配置文件／目录，批次 ID 或批次目录')
    parser.add_argument('--batch', dest='batch_override', help='兼容的批次覆盖参数')
    args = parser.parse_args()
    selection = audit_selection()
    verified = audit_batch(args.batch_override or args.batch or DEFAULT_EXPERIMENT)
    regression = read_json(RUNTIME / 'final-checks/regression-result.json')
    require(regression['passed'] and regression['test_source_sha256'] == sha256(ROOT / 'run_scripts/tests/test_local.py'), 'Current framework regression evidence is missing')
    outside_changes = {}
    for kind, flags in [('working_tree', []), ('index', ['--cached'])]:
        result = subprocess.run(['git', 'diff', *flags, '--name-status', '--', '.', ':!swe-bench-verified-cases'], cwd=ROOT.parent, text=True, capture_output=True, check=True)
        outside_changes[kind] = result.stdout.splitlines()
    require(not any(outside_changes.values()), 'Existing project has tracked changes outside the local benchmark')
    report = {'schema_version': 'swebench.local-verification/v1', 'checked_at': utc(), 'backend': 'local',
              'grading_revision': verify_sources(), 'selection': selection, 'batch': verified,
              'framework_regression': regression, 'existing_project_changes': outside_changes}
    if verified['case_count'] == 2 and verified['repeat'] == 1 and len(verified['modes']) == 2:
        report['smoke'] = verified
    write_json(ROOT / 'verification.json', report)
    print(json.dumps({'local_cases_passed': selection['passed'], 'active_cases': selection['case_count'],
                      'replacements': len(selection['replacements']), 'benchmark_runs_verified': verified['benchmark_runs'],
                      'framework_tests_passed': regression['test_count'], 'existing_project_changes': outside_changes,
                      'report': str(ROOT / 'verification.json')}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    try:
        main()
    except BenchmarkError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
