"""Plan or verify an offline, history-preserving promotion of adjudicated records."""

import argparse
from collections import Counter, defaultdict
import csv
import difflib
import io
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analysis.adjudicate_unknown_scores import build, unknown_counts
from analysis.evaluation_record_versions import PROMOTION, digest, promotion_records, safe_file
from analysis.review_score_consistency import encoded
from analysis.verify_evidence_adjudication import verify as verify_adjudication
from jsonschema.validators import validator_for
from run_scripts.evaluator import check_score as checker

CANONICAL = 'analysis/evidence-adjudication/facts-pass-8/adjudication.json'
HISTORY = 'analysis/evidence-adjudication/record-promotion/originals/'
INDEX = 'analysis/evaluation-records/run-index.csv'
RESULTS = 'analysis/evaluation-records/results.json'
OBSERVATIONS = 'analysis/evaluation-records/runtime-observations.csv'
UNRESOLVED = 'analysis/evaluation-records/unresolved-items.csv'


def csv_bytes(rows):
    output = io.StringIO(newline='')
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode()


def record_marker(original, revision, output_hash, provenance=None):
    marker = json.loads(original)
    marker['sha256'] = output_hash
    marker['evidence_adjudication'] = revision
    if provenance is not None:
        marker['provenance'] = {**marker.get('provenance', {}), **provenance}
    return encoded(marker)


def current_artifacts(manifest, files):
    def read(relative):
        return files.get(relative, safe_file(ROOT, relative).read_bytes())

    rows, observations, groups = [], [], defaultdict(list)
    for source in manifest['runs']:
        base = str(Path(source['original_score_path']).parent.parent)
        score_path, collected_path = base + '/evaluation/score.json', base + '/collection/collected.json'
        score_content, collected_content = read(score_path), read(collected_path)
        score, collected = json.loads(score_content), json.loads(collected_content)
        counts = unknown_counts(score)
        rows.append(dict(experiment=source['experiment'], run_id=source['run_id'], case_id=source['case_id'],
                         mode=source['mode'], repeat=source['repeat'], score_path=score_path,
                         score_sha256=digest(score_content), collected_path=collected_path,
                         collected_sha256=digest(collected_content), scoring_path=source['scoring_path'],
                         scoring_sha256=source['scoring_sha256'],
                         requirements=score['scores']['requirements'], stages=score['scores']['stages'],
                         order=score['scores']['order'], total=score['scores']['total'],
                         reliable_complete=json.dumps(score['reliable_complete']), unknown_leaf_count=sum(counts.values()),
                         unknown_leaf_counts=json.dumps(dict(counts), sort_keys=True),
                         wall_time_seconds=collected['summary']['wall_time_seconds'],
                         total_tokens=collected['summary']['total_tokens'],
                         adjudicated_score_path=source['score_path'], adjudicated_score_sha256=source['score_sha256'],
                         adjudicated_collected_path=source['collected_path'],
                         adjudicated_collected_sha256=source['collected_sha256']))
        interception = collected['completion_interceptions']
        identifiers = [event['event_id'] for event in interception['events']]
        observations.append(dict(experiment=source['experiment'], case_id=source['case_id'], mode=source['mode'],
                                 repeat=source['repeat'], coverage=interception['coverage'],
                                 recorded_events=len(identifiers), runs_with_events=int(bool(identifiers)),
                                 event_ids='|'.join(identifiers), collected_path=collected_path,
                                 collected_sha256=digest(collected_content)))
        groups[(source['experiment'], source['mode'])].append((source['case_id'], score, collected))
    methods = []
    for (experiment, mode), entries in sorted(groups.items()):
        cases = defaultdict(list)
        for case_id, score, collected in entries:
            cases[case_id].append((score, collected))
        scores = {name: statistics.mean(statistics.mean(score['scores'][name] for score, _ in repeats)
                                        for repeats in cases.values())
                  for name in ('requirements', 'stages', 'order', 'total')}
        methods.append(dict(experiment=experiment, mode=mode, runs=len(entries), cases=len(cases), mean_scores=scores,
                            confirmed_complete=sum(score['reliable_complete'] is True for _, score, _ in entries),
                            confirmed_not_complete=sum(score['reliable_complete'] is False for _, score, _ in entries),
                            overall_unknown=sum(score['reliable_complete'] is None for _, score, _ in entries),
                            unknown_scoring_leaves=sum(sum(unknown_counts(score).values()) for _, score, _ in entries)))
    results = dict(status='local_evaluation_records_not_published', scoring_revision=CANONICAL,
                   aggregation='Mean across repeats within each case, then equal-weight mean across cases.',
                   summary=manifest['summary'], methods=methods,
                   boundaries='Original logs, rubrics, requirements, costs and SWE outcomes are unchanged. '
                              'Paper artifacts remain at their preceding revision and are not current evaluation results.')
    current_rows = checker.indexed(rows, 'run_id')
    with (ROOT / 'analysis/evidence-adjudication/facts-pass-8/unresolved-items.csv').open(newline='') as stream:
        unresolved = list(csv.DictReader(stream))
    if len(unresolved) != manifest['summary']['unknown_scoring_leaves']:
        raise ValueError('Remaining scoring-leaf inventory changed')
    remaining_counts = Counter(item['run_id'] for item in unresolved)
    if any(remaining_counts[row['run_id']] != row['unknown_leaf_count'] for row in rows):
        raise ValueError('Remaining scoring leaves differ from live per-run scores')
    for item in unresolved:
        current = current_rows[item['run_id']]
        if current['reliable_complete'] != 'false':
            raise ValueError('Remaining item is not in a confirmed incomplete run')
        item.update(score_path=current['score_path'], collected_path=current['collected_path'])
    return {INDEX: csv_bytes(rows), OBSERVATIONS: csv_bytes(observations), RESULTS: encoded(results),
            UNRESOLVED: csv_bytes(unresolved)}


def plan():
    if safe_file(ROOT, PROMOTION).exists():
        verify()
        return {}
    previous = checker.load(ROOT / CANONICAL)
    rebuilt, generated = build(runtime_evidence=True, revision='facts-pass-8', resolve_facts=True)
    adjusted = {**previous, 'adjudication_script_sha256': rebuilt['adjudication_script_sha256']}
    if adjusted != rebuilt:
        raise ValueError('Canonical adjudication differs beyond its history-aware reader fingerprint')
    for location, content in generated.items():
        if str(location.relative_to(ROOT)) != CANONICAL and location.read_bytes() != content:
            raise ValueError('Canonical record rebuild differs: ' + str(location.relative_to(ROOT)))
    original_rows = checker.indexed(checker.load(ROOT / previous['source_manifest_path'])['runs'], 'run_id')
    files, changes = {}, []
    counts = Counter()

    def replace(relative, content, category):
        location = safe_file(ROOT, relative)
        original = location.read_bytes()
        if original == content:
            return
        if not original.endswith(b'\n') or b'\r' in original:
            raise ValueError('Record is not patch-safe UTF-8 with LF: ' + relative)
        original.decode('utf-8')
        backup = HISTORY + relative
        if safe_file(ROOT, backup).exists():
            raise ValueError('Refusing to overwrite historical record: ' + backup)
        files[backup], files[relative] = original, content
        changes.append(dict(path=relative, category=category, original_copy_path=backup,
                            original_sha256=digest(original), current_sha256=digest(content),
                            original_bytes=len(original), current_bytes=len(content)))
        counts[category] += 1

    for row in previous['runs']:
        original = original_rows[row['run_id']]
        for path_key, hash_key in [('original_score_path', 'original_score_sha256'), ('collected_path', 'collected_sha256')]:
            if digest(safe_file(ROOT, original[path_key]).read_bytes()) != original[hash_key]:
                raise ValueError('Evaluation destination changed before promotion: ' + original[path_key])
        base = str(Path(original['original_score_path']).parent.parent)
        score_content = safe_file(ROOT, row['score_path']).read_bytes()
        collected_content = safe_file(ROOT, row['collected_path']).read_bytes()
        if digest(score_content) != row['score_sha256'] or digest(collected_content) != row['collected_sha256']:
            raise ValueError('Adjudicated source changed: ' + row['run_id'])
        replace(original['original_score_path'], score_content, 'scores')
        replace(original['collected_path'], collected_content, 'collections')
        revision = dict(method='offline_original_evidence_adjudication', revision=CANONICAL,
                        run_id=row['run_id'], reliable_complete=row['reliable_complete'],
                        unknown_leaf_counts=row['unknown_leaf_counts'], model_or_platform_rerun=False,
                        validation='Frozen schemas and evidence-aware deterministic scoring checks; '
                                   'success means record validation, not task completion.',
                        checker_sha256=previous['checker_source_sha256'])
        collection_marker_path = base + '/collection/success.json'
        collection_marker = record_marker(safe_file(ROOT, collection_marker_path).read_bytes(), revision, digest(collected_content))
        replace(collection_marker_path, collection_marker, 'collection_markers')
        provenance = dict(collection_sha256=digest(collected_content), collection_marker_sha256=digest(collection_marker),
                          scoring_sha256=row['scoring_sha256'], score_schema_sha256=row['score_schema_sha256'])
        evaluation_marker_path = base + '/evaluation/success.json'
        evaluation_marker = record_marker(safe_file(ROOT, evaluation_marker_path).read_bytes(), revision,
                                          digest(score_content), provenance)
        replace(evaluation_marker_path, evaluation_marker, 'evaluation_markers')
    replace(CANONICAL, encoded(rebuilt), 'adjudication_manifest')
    files.update(current_artifacts(rebuilt, files))
    manifest = dict(schema_version=1, status='local_evaluation_records_promoted_not_published',
                    revision=CANONICAL, revision_sha256=digest(encoded(rebuilt)),
                    previous_revision_sha256=digest(safe_file(ROOT, CANONICAL).read_bytes()),
                    source_manifest_path=previous['source_manifest_path'],
                    source_manifest_sha256=previous['source_manifest_sha256'], summary=previous['summary'],
                    updated_file_counts=dict(counts), files=changes,
                    generated_artifacts={relative: digest(files[relative]) for relative in (INDEX, OBSERVATIONS, RESULTS, UNRESOLVED)},
                    unresolved_source_sha256=digest((ROOT / 'analysis/evidence-adjudication/facts-pass-8/unresolved-items.csv').read_bytes()),
                    version_reader_sha256=digest((ROOT / 'analysis/evaluation_record_versions.py').read_bytes()),
                    preservation='Original versions are retained byte-for-byte. No raw evidence, frozen rubric, '
                                 'requirement result, candidate, cost, paper artifact or SWE outcome is changed.')
    files[PROMOTION] = encoded(manifest)
    return files


def patch_text(files):
    output = ['*** Begin Patch\n']
    for relative, content in files.items():
        location = safe_file(ROOT, relative)
        text = content.decode('utf-8')
        if not text.endswith('\n') or '\r' in text:
            raise ValueError('Output is not patch-safe UTF-8 with LF: ' + relative)
        if location.exists():
            old = location.read_text()
            if old == text:
                continue
            hunks = list(difflib.unified_diff(old.splitlines(True), text.splitlines(True), n=3))[2:]
            output.append('*** Update File: ' + relative + '\n')
            output.extend('@@\n' if line.startswith('@@ ') else line for line in hunks)
        else:
            output.append('*** Add File: ' + relative + '\n')
            output.extend('+' + line for line in text.splitlines(True))
    output.append('*** End Patch\n')
    return ''.join(output)


def verify():
    manifest = checker.load(ROOT / PROMOTION)
    if manifest.get('completion_diagnostic_revision'):
        from analysis.audit_completion_logs import REPORT, audit
        if digest((ROOT / manifest['completion_diagnostic_revision']).read_bytes()) != manifest['completion_diagnostic_revision_sha256']:
            raise ValueError('Completion diagnostic correction manifest changed')
        if audit(ROOT) != checker.load(ROOT / REPORT):
            raise ValueError('Completion diagnostic audit differs from original root logs')
    versions = promotion_records(ROOT)
    if digest(safe_file(ROOT, CANONICAL).read_bytes()) != manifest['revision_sha256']:
        raise ValueError('Promoted adjudication revision changed')
    if digest((ROOT / 'analysis/evaluation_record_versions.py').read_bytes()) != manifest['version_reader_sha256']:
        raise ValueError('Version reader changed')
    if digest((ROOT / 'analysis/evidence-adjudication/facts-pass-8/unresolved-items.csv').read_bytes()) != manifest['unresolved_source_sha256']:
        raise ValueError('Original remaining-item inventory changed')
    for relative, record in versions.items():
        if digest(safe_file(ROOT, relative).read_bytes()) != record['current_sha256']:
            raise ValueError('Promoted record changed: ' + relative)
        if digest(safe_file(ROOT, record['original_copy_path']).read_bytes()) != record['original_sha256']:
            raise ValueError('Preserved record changed: ' + relative)
    canonical = checker.load(ROOT / CANONICAL)
    original = checker.load(ROOT / canonical['source_manifest_path'])
    if digest(encoded(original)) != manifest['source_manifest_sha256']:
        raise ValueError('Original review manifest changed')
    from run_scripts.collector.ariadne_execution import load_execution
    from run_scripts.collector.skill_execution import load_execution as load_skill

    for row in canonical['runs']:
        base = (ROOT / row['original_score_path']).parent.parent
        score_path, collected_path = base / 'evaluation/score.json', base / 'collection/collected.json'
        if digest(score_path.read_bytes()) != row['score_sha256'] or digest(collected_path.read_bytes()) != row['collected_sha256']:
            from analysis.audit_completion_logs import verify_current_records
            verify_current_records(ROOT, row)
        score, collected, config = (checker.load(location) for location in (score_path, collected_path, ROOT / row['scoring_path']))
        for location, value in [(ROOT / row['score_schema_path'], score),
                                ((ROOT / row['scoring_path']).parent / 'collected.schema.json', collected)]:
            schema = checker.load(location)
            validator_for(schema)(schema).validate(value)
        external = load_execution(collected, base, verify_raw=False)
        if external is None:
            external = load_skill(collected, base, verify_raw=False)
        checker.verify_score(config, collected, score, external=external,
                             native_durations=row['native_duration_proofs'], candidate_implementation=True)
        collection_marker = checker.load(base / 'collection/success.json')
        evaluation_marker = checker.load(base / 'evaluation/success.json')
        if (collection_marker['sha256'] != digest(collected_path.read_bytes())
                or evaluation_marker['sha256'] != digest(score_path.read_bytes())
                or evaluation_marker['provenance']['collection_sha256'] != digest(collected_path.read_bytes())
                or evaluation_marker['provenance']['collection_marker_sha256'] != digest((base / 'collection/success.json').read_bytes())
                or evaluation_marker['provenance']['scoring_sha256'] != row['scoring_sha256']
                or evaluation_marker['provenance']['score_schema_sha256'] != row['score_schema_sha256']):
            raise ValueError('Promoted marker provenance mismatch: ' + row['run_id'])
        for marker in (collection_marker, evaluation_marker):
            revision = marker['evidence_adjudication']
            if (revision['run_id'] != row['run_id'] or revision['reliable_complete'] != score['reliable_complete']
                    or revision['unknown_leaf_counts'] != dict(unknown_counts(score))
                    or revision['model_or_platform_rerun'] is not False):
                raise ValueError('Promoted marker adjudication mismatch: ' + row['run_id'])
    for relative, content in current_artifacts(canonical, {}).items():
        if safe_file(ROOT, relative).read_bytes() != content or digest(content) != manifest['generated_artifacts'][relative]:
            raise ValueError('Current evaluation index differs: ' + relative)
    independent = verify_adjudication(CANONICAL)
    rebuilt, generated = build(runtime_evidence=True, revision='facts-pass-8', resolve_facts=True)
    for location, content in generated.items():
        if location.read_bytes() != content:
            raise ValueError('Historical reproduction differs: ' + str(location.relative_to(ROOT)))
    return dict(status='passed', checked_live_runs=len(canonical['runs']),
                updated_file_counts=manifest['updated_file_counts'], census=rebuilt['summary'],
                history_checks=independent['checks'], generated_artifacts=list(manifest['generated_artifacts']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan-patch', action='store_true', help='Print a patch; do not write any records.')
    args = parser.parse_args()
    if args.plan_patch:
        print(patch_text(plan()), end='')
    else:
        print(json.dumps(verify(), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
