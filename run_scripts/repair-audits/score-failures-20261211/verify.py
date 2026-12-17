#!/usr/bin/env python3
"""Validate all scores before updating checker provenance; preserve originals."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from run_scripts.evaluator.check_score import verify_score
from run_scripts.evaluator.evaluate import check_schema, check_score_evidence, digest, CHECKER, read_inputs
from run_scripts.evaluator.input_checks import Job, make_validator
from run_scripts.runner.postprocess import file_signature
from run_scripts.runner.run import batch_lock, obj, require, utc, write_json

AUDIT = Path(__file__).resolve().parent
BATCH = ROOT/'run_scripts/batches/ariadne-ablation-full-deepseekv4'


def validate_run(root):
    root = Path(root)
    job = Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-')))
    # Use the normal handoff validator, including raw execution reconstruction,
    # collection schema, tool-event hash, evidence-tree hash and input signature.
    inputs = read_inputs(job, root/'collection/success.json')
    collected, config = inputs.collected, inputs.scoring
    score = obj(root/'evaluation/score.json')
    marker = obj(root/'evaluation/success.json')
    require(marker.get('schema_version') == 'benchmark.evaluation.v1' and
            marker.get('status') == 'success' and marker.get('output_file') == 'score.json' and
            marker.get('run') == score['run'], 'invalid score success marker')
    require(marker['sha256'] == digest(root/'evaluation/score.json'), 'score marker hash mismatch')
    check_schema(score, make_validator(obj(inputs.score_schema)))
    verify_score(config, collected, score, external=inputs.external_execution)
    check_score_evidence(score, job)
    provenance = marker['provenance']
    require({k: v for k, v in provenance.items() if k != 'checker_sha256'} ==
            {k: v for k, v in inputs.provenance.items() if k != 'checker_sha256'},
            'score provenance does not match validated inputs')
    original = AUDIT/'runs'/job.label/'original/collection/collected.json'
    if original.exists():
        before = obj(original)
        for field in ['run', 'messages', 'summary', 'model_usage', 'ab_cd_wait_traces']:
            require(before[field] == collected[field], 'repair changed measured run facts: '+field)
    require(not (root/'evaluation/error.json').exists(), 'stale scoring error marker')
    return dict(row=dict(label=job.label, mode=job.mode, score=score['scores']['normalized_total'],
                         reliable_complete=score['reliable_complete'], score_sha256=marker['sha256']),
                root=str(root), marker=marker, validated_provenance=inputs.provenance)


def validate_result(root):
    try:
        return validate_run(root)
    except Exception as error:
        return dict(error=dict(label='/'.join(Path(root).parts[-3:]), reason=str(error)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--concurrency', type=int, default=3)
    args = parser.parse_args()
    require(args.concurrency > 0, 'concurrency must be positive')
    with batch_lock(BATCH, 'score'), batch_lock(BATCH, 'collect'):
        manifest = obj(AUDIT/'manifest.json')
        rows, errors, markers = [], [], []
        with ProcessPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [pool.submit(validate_result, root) for root in sorted(BATCH.glob('*/*/repeat-*'))]
            for future in as_completed(futures):
                result = future.result()
                if 'error' in result:
                    errors.append(result['error'])
                    print('VALIDATION_FAILED', json.dumps(result['error'], ensure_ascii=False), flush=True)
                else:
                    rows.append(result['row'])
                    markers.append((Path(result['root']), result['marker'], result['validated_provenance']))
                if (len(rows) + len(errors)) % 25 == 0:
                    print('VALIDATED_WITH_INPUT_PREFLIGHT', len(rows), 'FAILED', len(errors), flush=True)
        write_json(AUDIT/'validation-errors.json', errors)
        require(len(rows) == 200 and not errors, 'batch validation did not pass: '+str(errors[:5]))
        require(all(file_signature(BATCH/name) == sha for name, sha in manifest['batch_identity'].items()),
                'execution batch metadata or events changed')
        changed_scores = [label for label, hashes in manifest['existing_success'].items()
                          if digest(BATCH/label/'evaluation/score.json') != hashes['score.json']]
        # The checker changed, so update provenance only after every score passes.
        checker_sha = digest(CHECKER)
        provenance_changes = []
        for root, marker, validated_provenance in markers:
            if marker['provenance']['checker_sha256'] == checker_sha:
                continue
            backup = AUDIT/'checker-provenance-backups'/Path(*root.parts[-3:])/'success.json'
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                shutil.copy2(root/'evaluation/success.json', backup)
            provenance_changes.append(dict(label='/'.join(root.parts[-3:]),
                                           before=marker['provenance']['checker_sha256'], after=checker_sha))
            require(validated_provenance['checker_sha256'] == checker_sha, 'checker changed during verification')
            marker['provenance'] = validated_provenance
            marker['checker_revalidated_at'] = utc()
            marker['checker_revalidation_audit'] = str(AUDIT/'summary.json')
            write_json(root/'evaluation/success.json', marker)
        repairs = [obj(path) for path in (AUDIT/'runs').glob('*/*/repeat-*/result.json')]
        summary = dict(batch=str(BATCH), verified_at=utc(), total=200, valid_scores=len(rows), failures=errors,
                       original_failed_total=len(manifest['failed_labels']),
                       original_failed_repaired=sum((BATCH/label/'evaluation/success.json').exists() for label in manifest['failed_labels']),
                       additional_regression_repairs=changed_scores,
                       existing_score_bodies_unchanged=len(manifest['existing_success'])-len(changed_scores),
                       source_binding_repairs=[r['label'] for r in repairs if r.get('source_binding_repaired')],
                       ab_business_repairs=[r['label'] for r in repairs if r.get('ab_business_repaired')],
                       checker_provenance_updates=len(provenance_changes),
                       modes=dict(Counter(r['mode'] for r in rows)), execution_metadata_unchanged=True,
                       full_input_preflight=True,
                       measured_costs_and_timestamps_unchanged=True)
        write_json(AUDIT/'checker-provenance-changes.json', provenance_changes)
        write_json(AUDIT/'validated-scores.json', rows)
        write_json(AUDIT/'summary.json', summary)
        print('FINAL', json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
