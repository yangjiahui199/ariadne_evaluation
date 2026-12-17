#!/usr/bin/env python3
"""Check final published markers and report recovered and remaining evidence."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
import argparse
import hashlib
import os
from pathlib import Path
import json
import shutil
import sys
import uuid

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from run_scripts.collector.tool_events import logic_signature
from run_scripts.evaluator.evaluate import CHECKER, digest, read_inputs, check_schema, check_score_evidence, already_scored
from run_scripts.evaluator.check_score import verify_score
from run_scripts.evaluator.input_checks import Job, make_validator
from run_scripts.runner.postprocess import file_signature
from run_scripts.runner.run import obj, require, utc, write_json, batch_lock

AUDIT = Path(__file__).resolve().parent
BATCHES = [ROOT/'run_scripts/batches'/n for n in ['ariadne-ablation-full-deepseekv4', 'ariadne-effect-full']]
EXPECTED_RUNS = 200


def input_stamp(root):
    """Detect input changes since their full hash validation, without re-reading bytes."""
    digest = hashlib.sha256()
    targets = ['evidences', 'case_snapshot', 'collection/verification', 'collection/tool-events.json',
               'collection/collected.json', 'collection/success.json', 'evaluation/score.json', 'evaluation/success.json']
    for relative in targets:
        target = root/relative
        paths = [target]
        if target.is_dir() and not target.is_symlink():
            for parent, directories, files in os.walk(target, followlinks=False):
                directories.sort()
                paths.extend(Path(parent)/name for name in sorted([*directories, *files]))
        for path in paths:
            try:
                info = path.lstat()
                value = [info.st_dev, info.st_ino, info.st_mode, info.st_size, info.st_mtime_ns, info.st_ctime_ns,
                         os.readlink(path) if path.is_symlink() else None]
            except FileNotFoundError:
                value = None
            digest.update(json.dumps([str(path.relative_to(root)), value]).encode()+b'\n')
    return digest.hexdigest()


def validate_current(root):
    root = Path(root).resolve()
    job = Job(root, root.parent.parent.name, root.parent.name, int(root.name.removeprefix('repeat-')))
    started = utc()
    stamp = input_stamp(root)
    cm = obj(root/'collection/success.json')
    require(cm.get('input_signature') is not None, 'complete validation requires a recorded input signature')
    inputs = read_inputs(job, root/'collection/success.json')
    score = obj(root/'evaluation/score.json')
    marker = obj(root/'evaluation/success.json')
    check_schema(score, make_validator(obj(inputs.score_schema)))
    verify_score(inputs.scoring, inputs.collected, score, external=inputs.external_execution)
    check_score_evidence(score, job)
    require(already_scored(root/'evaluation', inputs) and marker.get('run') == score['run'],
            'score marker does not match current validated inputs')
    require(not (root/'evaluation/error.json').exists(), 'stale error marker')
    require(input_stamp(root) == stamp, 'input changed during complete validation')
    return dict(root=str(root), started_at=started, validated_at=utc(), input_stamp=stamp,
                collected_sha256=inputs.provenance['collection_sha256'],
                collection_marker_sha256=inputs.provenance['collection_marker_sha256'],
                score_sha256=marker['sha256'], provenance=inputs.provenance)


def validation_result(root):
    try:
        return validate_current(root)
    except Exception as error:
        return dict(root=str(root), error=str(error))


def preflight(roots, workers):
    validated, failures = {}, []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(validation_result, root): root for root in roots}
        for future in as_completed(futures):
            root = futures[future]
            try:
                record = future.result()
            except Exception as error:
                record = dict(root=str(root), error=str(error))
            if 'error' in record:
                failures.append(record)
                print('CURRENT_INPUT_FAILED', json.dumps(record, ensure_ascii=False), flush=True)
            else:
                validated[str(root)] = record
            if (len(validated)+len(failures)) % 25 == 0:
                print('CURRENT_INPUT_CHECKED', len(validated), '/', len(roots), 'FAILED', len(failures), flush=True)
    return validated, failures


def statistics(report, score):
    waits = score['metrics']['ab_cd_long_sleep']
    return dict(cost_complete=report['summary']['token_usage_complete'],
                has_unknown_wait=any(r['verdict']=='unknown' for r in waits),
                unknown_wait_tasks=sum(r['verdict']=='unknown' for r in waits),
                wait_task_verdicts=dict(Counter(r['verdict'] for r in waits)),
                reliable_complete=score['reliable_complete'])


def aggregate(validated, validation_started_at):
    baseline = obj(AUDIT/'baseline.json')
    summaries, all_rows = {}, []
    checker = digest(CHECKER)
    for batch in BATCHES:
        counts = Counter()
        before = Counter()
        residual_cost, residual_wait = [], []
        roots = sorted(batch.glob('*/*/repeat-*'))
        require(len(roots)==EXPECTED_RUNS, 'unexpected repeat count')
        for root in roots:
            current_validation = validated[str(root)]
            require(input_stamp(root) == current_validation['input_stamp'], 'input changed after complete validation: '+str(root))
            label='/'.join(root.parts[-3:])
            report, cm = obj(root/'collection/collected.json'), obj(root/'collection/success.json')
            score, sm = obj(root/'evaluation/score.json'), obj(root/'evaluation/success.json')
            require(cm['sha256']==file_signature(root/'collection/collected.json'), 'collection hash mismatch')
            require(sm['sha256']==file_signature(root/'evaluation/score.json'), 'score hash mismatch')
            require(cm['collector_logic_signature']==logic_signature(root.parent.name), 'obsolete collector signature')
            require(sm['provenance']['checker_sha256']==checker, 'obsolete checker signature')
            require(sm['provenance']['collection_sha256']==cm['sha256'] and
                    sm['provenance']['collection_marker_sha256']==file_signature(root/'collection/success.json'), 'invalid handoff')
            require(sm['provenance'] == current_validation['provenance'] and
                    sm['sha256'] == current_validation['score_sha256'], 'published data changed after current preflight')
            audit=obj(Path(sm['evidence_closure_audit'])/'result.json')
            require(audit['status']=='validated' and audit['score_sha256']==sm['sha256'] and
                    audit['collected_sha256']==cm['sha256'], 'published result lacks current complete validation')
            require(audit['raw_signature']==cm['input_signature'], 'raw signature mismatch')
            require(not (root/'evaluation/error.json').exists(), 'stale error marker')
            current=statistics(report,score)
            counts['validated_runs']+=1
            counts['cost_complete_runs']+=current['cost_complete']
            counts['unknown_wait_runs']+=current['has_unknown_wait']
            counts['unknown_wait_tasks']+=current['unknown_wait_tasks']
            if not current['cost_complete']:residual_cost.append(label)
            if current['has_unknown_wait']:residual_wait.append(label)
            original=None
            for marker in (AUDIT/'runs'/batch.name/label/'attempts').glob('*/before/collection/success.json'):
                if not obj(marker).get('evidence_closure_method'):
                    original=marker.parent.parent
                    break
            require(original is not None, 'missing initial pre-repair snapshot')
            old_report,old_score=obj(original/'collection/collected.json'),obj(original/'evaluation/score.json')
            old=statistics(old_report,old_score)
            before['unknown_wait_runs']+=old['has_unknown_wait']
            before['unknown_wait_tasks']+=old['unknown_wait_tasks']
            before['cost_complete_runs']+=old['cost_complete']
            counts['scores_changed']+=abs(old_score['scores']['normalized_total']-score['scores']['normalized_total'])>1e-8
            require(old_report['model_usage']==report['model_usage'], 'native model usage changed')
            require(old_report['summary']['total_tokens']==report['summary']['total_tokens'], 'known costs changed')
            require(old_report['run']==report['run'] and old_report['messages']==report['messages'], 'execution identity or messages changed')
            require(old_report['requirement_checks']==report['requirement_checks'], 'requirement facts changed')
            require([(a['attempt_id'],a['task_id'],a['status']) for a in old_report['stage_attempts']]==
                    [(a['attempt_id'],a['task_id'],a['status']) for a in report['stage_attempts']], 'actual attempts changed')
            if 'provenance' in cm and 'collection_sha256' in cm['provenance']:
                require(cm['provenance']['collection_sha256']==cm['sha256'], 'stale inner hash')
            if cm.get('method')=='manual_validated':
                validation=obj(root/cm['validation_report'])
                require(validation['collected_sha256']==cm['sha256'] and
                        cm['validation_sha256']==file_signature(root/cm['validation_report']), 'stale manual validation report')
            all_rows.append(dict(batch=batch.name,label=label,before_score=old_score['scores']['normalized_total'],
                                 after_score=score['scores']['normalized_total'],before=old,after=current))
        require(all(file_signature(batch/name)==sha for name,sha in baseline[batch.name].items()), 'execution batch files changed')
        summaries[batch.name]=dict(before=dict(before),after=dict(counts),remaining_incomplete_cost_runs=residual_cost,
                                   remaining_unknown_wait_runs=residual_wait,full_input_preflight=True,
                                   native_costs_and_business_results_unchanged=True,execution_metadata_unchanged=True)
    result=dict(status='passed',validation_started_at=validation_started_at,verified_at=utc(),
                validated_runs=len(validated),failures=[],batches=summaries,
                validation_scope='current_full_input_preflight_and_score_checks')
    write_json(AUDIT/'summary.json',result)
    write_json(AUDIT/'final-scores.json',all_rows)
    write_json(AUDIT/'current-input-validation.json', list(validated.values()))
    print(json.dumps(result,ensure_ascii=False),flush=True)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args(argv)
    require(args.workers > 0, 'workers must be positive')
    started = utc()
    validated, failures = {}, []
    with ExitStack() as stack:
        for batch in BATCHES:
            stack.enter_context(batch_lock(batch, 'collect'))
            stack.enter_context(batch_lock(batch, 'score'))
        previous = AUDIT/'summary.json'
        if previous.exists():
            history = AUDIT/'summary-history'
            history.mkdir(exist_ok=True)
            shutil.copy2(previous, history/(started.replace(':','-')+'-'+uuid.uuid4().hex+'.json'))
        roots = [root for batch in BATCHES for root in sorted(batch.glob('*/*/repeat-*'))]
        write_json(previous, dict(status='validating', validation_started_at=started, expected_runs=len(roots),
                                 validated_runs=0, failures=[], full_input_preflight=False))
        try:
            require(all(len(list(batch.glob('*/*/repeat-*')))==EXPECTED_RUNS for batch in BATCHES), 'unexpected repeat count')
            initial_code = digest(CHECKER)
            initial_logic = {root.parent.name:logic_signature(root.parent.name) for root in roots}
            validated, failures = preflight(roots, args.workers)
            write_json(AUDIT/'current-input-validation-errors.json', failures)
            require(not failures and len(validated)==len(roots), 'current input validation failed')
            require(digest(CHECKER)==initial_code and all(logic_signature(mode)==value for mode,value in initial_logic.items()),
                    'validation code changed during preflight')
            aggregate(validated, started)
            return 0
        except BaseException as error:
            if not failures:
                failures = [dict(error=str(error) or type(error).__name__)]
            result = dict(status='failed', validation_started_at=started, verified_at=utc(), expected_runs=len(roots),
                          validated_runs=len(validated), failures=failures, full_input_preflight=False)
            write_json(previous, result)
            print('SUMMARY_FAILED', json.dumps(result, ensure_ascii=False), flush=True)
            if not isinstance(error, Exception):
                raise
            return 1


if __name__=='__main__':
    sys.exit(main())
