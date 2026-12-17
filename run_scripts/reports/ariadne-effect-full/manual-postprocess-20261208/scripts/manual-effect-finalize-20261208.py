from pathlib import Path
import collections, datetime, hashlib, json, math, re
from jsonschema import Draft202012Validator, FormatChecker

BASE = Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full')
FACTS = Path('/data00/tmp/manual-effect-two-facts-20261208')
CASES = ['fatih-color-writer-count-multi', 'pygments-kotlin-companion-multi']

def read(p):
    return json.loads(p.read_text())

def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + '\n')

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def instant(s):
    return datetime.datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def refs(value):
    if isinstance(value, dict):
        if {'path', 'origin', 'locator', 'note'} <= value.keys():
            yield value
        else:
            for v in value.values():
                yield from refs(v)
    elif isinstance(value, list):
        for v in value:
            yield from refs(v)

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, note=note, origin=origin)

def full_manifests(path):
    text = path.read_text(); decoder = json.JSONDecoder(); pos = 0
    while (pos := text.find('{', pos)) >= 0:
        try:
            obj, length = decoder.raw_decode(text[pos:]); pos += length
        except ValueError:
            pos += 1; continue
        if isinstance(obj, dict) and isinstance(obj.get('manifest'), list):
            if len(obj['manifest']) == obj['entry_count']:
                digest = hashlib.sha256(('dev_sim.snapshot/v1\n' + json.dumps(obj['manifest'], ensure_ascii=False, separators=(',', ':'))).encode()).hexdigest()
                assert digest == obj['snapshot_id']
                yield obj

def correct(case):
    root = BASE / case / 'ariadne_traex/repeat-1'
    col = read(root / 'collection/collected.json'); facts = read(FACTS / (case + '.json'))
    snapshots = read(FACTS / (case + '-snapshots.json'))
    evidence_proofs = []
    # Full persisted tool output, rather than the truncated CLI preview, proves
    # that the normalized source and test bytes belonged to the early delivery.
    if case.startswith('pygments'):
        for delivery, session in [('primary-contract', '01a24500-aae0-7ad2-bca7-254ae1285c20'), ('secondary-contract', '01a24564-8a09-77d1-ab1a-f0d14588b38b')]:
            candidates = (root / 'evidences/trae/sessions/2026/12/05').glob('*' + session + '*.artifacts/tool-results/exec_command-*.txt')
            found = None
            for path in candidates:
                for manifest in full_manifests(path):
                    actual = {e['path']: e for e in manifest['manifest']}
                    expected = [e for group in snapshots['snapshots'][delivery].values() for e in group['entries']]
                    if all(actual.get(e['path']) == e for e in expected):
                        found = (path, manifest, len(expected)); break
                if found: break
            assert found, delivery
            path, manifest, count = found
            proof = ev(path.relative_to(root), '$.manifest (JSON object following REVIEW snapshot)', '运行时完整逐文件清单与本轮归档源码、测试逐字节匹配；完整清单哈希和 entry_count 已复核。')
            evidence_proofs.append(dict(delivery_id=delivery, manifest_snapshot=manifest['snapshot_id'], manifest_entries=len(manifest['manifest']), compared_noncache_entries=count, differences=0, evidence=proof))
            for d in col['deliveries']:
                if d['delivery_id'] == delivery: d['evidence'].append(proof)
            for a in col['stage_attempts']:
                if a['delivery_id'] == delivery and a['source_snapshot']:
                    a['evidence'].append(proof)
            for check in col['requirement_checks']:
                if check['delivery_id'] == delivery: check['evidence'].append(proof)

    # Attach real source/diff reads to the two analyses performed in a CI handler.
    for a in col['stage_attempts']:
        if a['stage'] != 'requirement_analysis' or ':' not in a['attempt_id']: continue
        for tool in facts['tools']:
            if tool['message_order'] != a['message_order']: continue
            args = tool['args']; command = args.get('command', '')
            chosen = (tool['name'] == 'Bash' and 'git diff' in command and '<<' not in command) or (tool['name'] == 'Read' and any(x in args.get('file_path', '') for x in ['color.go', 'color_test.go', 'jvm.py', 'test_regexlexer.py', 'plan.json', 'plan.md']))
            if chosen:
                a['evidence'].append(ev(tool['path'], f"lines {tool['start_line']}-{tool['end_line']}; call_id={tool['call_id']}", '同一当前处理会话实际读取候选、差异或验收计划，结合逐项分析结果证明业务分析已执行。'))
        assert len(a['evidence']) > 1

    # Recompute interception facts directly from the complete original root log.
    event_path = root / facts['session_path'] / 'events.jsonl'
    events = [json.loads(line) for line in event_path.read_text().splitlines()]
    assert events[0]['seq'] == 1 and all(b['seq'] == a['seq'] + 1 for a, b in zip(events, events[1:]))
    assert events[-1]['type'] == 'execution_state.finished'
    blocked = [(i + 1, e) for i, e in enumerate(events) if e.get('type') == 'completion_gate.evaluated' and e.get('status') == 'blocked']
    byturn = {m.get('turn_id'): m['message_order'] for m in facts['messages']}
    byorder = {max(d['message_orders']): d['delivery_id'] for d in read(root / 'case_snapshot/evaluation/scoring.json')['deliveries']}
    col['completion_interceptions']['events'] = [dict(event_id=e['completion_gate_id'], occurred_at=e['created_at'], delivery_id=byorder.get(byturn.get(e.get('turn_id'))), reason=e.get('reason', 'Completion 拦截'), evidence=[ev(event_path.relative_to(root), f'line {line}; seq={e["seq"]}', '真实门禁评估为 blocked。')]) for line, e in blocked]
    col['completion_interceptions']['reason'] = f"根事件日志 seq=1..{events[-1]['seq']} 连续，涵盖逐轮投递与最后终态；实际 completion_gate.evaluated 事件全部复核。"

    # Give all evidence a usable locator, including source inspection and directories.
    for ref in refs(col):
        if not ref['locator']:
            ref['locator'] = 'candidate files under this delivery directory' if (root / ref['path']).is_dir() else 'entire file contents'
    write(root / 'collection/collected.json', col)
    write(root / 'collection/verification/manual-fact-audit.json', dict(schema_version='benchmark.manual-fact-audit.v1', snapshot_proofs=evidence_proofs, root_event_count=len(events), completion_evaluations=dict(collections.Counter(e.get('status') for e in events if e.get('type') == 'completion_gate.evaluated')), blocked_count=len(blocked), note='分析、实现阶段不根据固定 Node 路径判定；不补记精确阶段时间。'))

def validate(case):
    root = BASE / case / 'ariadne_traex/repeat-1'
    col = read(root / 'collection/collected.json'); score = read(root / 'evaluation/score.json'); cfg = read(root / 'case_snapshot/evaluation/scoring.json'); facts = read(FACTS / (case + '.json'))
    for filename, value in [('collected', col), ('score', score)]:
        schema = read(root / f'case_snapshot/evaluation/{filename}.schema.json')
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(value)
    original = read(root / 'evidences/collect-input.json')['run']
    assert col['run'] == original and all(score['run'][k] == col['run'][k] for k in score['run'])
    assert col['run']['case_id'] == case
    attempts = {a['attempt_id']: a for a in col['stage_attempts']}
    deliveries = {d['delivery_id']: d for d in col['deliveries']}
    messages = {m['message_order']: m for m in col['messages']}
    assert len(attempts) == len(col['stage_attempts'])
    assert set(messages) == {m['message_order'] for m in facts['messages']}
    for m in facts['messages']:
        assert all(messages[m['message_order']][k] == m[k] for k in ['sent_at', 'received_at', 'responded_at', 'turn_ended_at'])
    checks = {(x['delivery_id'], x['requirement_id']) for x in col['requirement_checks']}
    assert checks == {(d['delivery_id'], rid) for d in cfg['deliveries'] for rid in d['requirement_ids']}
    for spec in cfg['deliveries']:
        d = deliveries[spec['delivery_id']]; order = max(spec['message_orders']); m = messages[order]
        assert d['window_opened_at'] == m['received_at']
        assert d['cutoff_at'] == (col['run']['ended_at'] if spec['deadline']['event'] == 'run_end' else m['turn_ended_at'])
        assert instant(d['window_opened_at']) <= instant(d['snapshot_at']) <= instant(d['cutoff_at'])
        for ref in d['stage_refs']:
            assert ref['attempt_id'] in attempts and attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    unique_evidence = {(e['path'], e['locator'], e['origin']) for obj in [col, score] for e in refs(obj)}
    lengths = {}
    for path, locator, origin in unique_evidence:
        p = (root / path).resolve(); assert p.is_relative_to(root.resolve()) and p.exists(), path
        assert isinstance(locator, str) and locator.strip(), path
        assert p.is_relative_to(root / ('collection/verification' if origin == 'collector' else 'evidences'))
        if origin == 'collector': assert p.is_file()
        match = re.search(r'\blines?\s+(\d+)(?:-(\d+))?', locator)
        if match:
            if p not in lengths: lengths[p] = sum(1 for _ in p.open())
            assert 1 <= int(match[1]) <= int(match[2] or match[1]) <= lengths[p], (path, locator)
    session_sums = collections.defaultdict(lambda: collections.Counter())
    keys = set()
    for u in col['model_usage']:
        key = (u['session_id'], u['call_id'], u['usage_scope']); assert key not in keys; keys.add(key)
        for name in ['input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_output_tokens', 'cache_creation_input_tokens']:
            session_sums[u['session_id']][name] += u.get(name) or 0
    for session in facts['sessions']:
        assert all(session_sums[session['session_id']][k] == session['final_usage'].get(k, 0) for k in session['summed'])
    assert set(session_sums) == {x['agent_session_id'] for x in facts['central_usage'] if x.get('agent_session_id')}
    assert col['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in col['model_usage'])
    intervals = sorted((instant(a['submitted_at']), instant(a['finished_at'])) for a in attempts.values() if a['task_id'])
    merged = []
    for start, end in intervals:
        assert instant(col['run']['started_at']) <= start <= end <= instant(col['run']['ended_at'])
        if merged and start <= merged[-1][1]: merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else: merged.append((start, end))
    assert math.isclose(col['summary']['platform_wait_seconds'], sum((b-a).total_seconds() for a,b in merged))
    for k, v in col['summary'].items(): assert score['metrics'][k] == v
    leaf_verdicts = []; totals = collections.Counter(); maximums = collections.Counter()
    for d in score['deliveries']:
        cd = deliveries[d['delivery_id']]; spec = next(x for x in cfg['deliveries'] if x['delivery_id'] == d['delivery_id'])
        for kind, key in [('requirements', 'requirements'), ('stages', 'stages'), ('order', 'order_rules')]:
            rows = d[key]; totals[kind] += sum(x['points'] for x in rows); maximums[kind] += sum(x['max_points'] for x in rows)
            assert math.isclose(d['scores'][kind], sum(x['points'] for x in rows))
            for x in rows:
                assert 0 <= x['points'] <= x['max_points']
                leaves = x['dimensions'] if kind == 'stages' else [x]
                if kind == 'stages':
                    assert math.isclose(x['points'], sum(v['points'] for v in leaves))
                    assert math.isclose(x['max_points'], sum(v['max_points'] for v in leaves))
                    for aid in x['attempt_ids']:
                        a = attempts[aid]
                        assert a['delivery_id'] == cd['delivery_id'] and a['status'] == 'passed'
                        assert instant(cd['window_opened_at']) <= instant(a['result_observed_at']) <= instant(cd['cutoff_at'])
                        assert a['stage'] == 'requirement_analysis' or a['source_snapshot'] == cd['source_snapshot']
                for v in leaves:
                    assert math.isclose(v['points'], v['max_points'] if v['verdict'] == 'passed' else 0)
                    leaf_verdicts.append(v['verdict'])
            if kind == 'order':
                current = [attempts[r['attempt_id']] for r in cd['stage_refs']]
                for x in rows:
                    rule = next(r for r in cfg['order_rules'] if r['id'] == x['id'])
                    afters = [a for a in current if a['stage'] == rule['after']]; assert afters
                    for after in afters:
                        submission = instant(after['submitted_at'] or after['started_at']); assert submission
                        for stage in rule['before']:
                            before = [a for a in current if a['stage'] == stage and a['status'] == 'passed' and instant(a['result_observed_at']) <= submission]
                            before = [a for a in before if all(stage not in names or (after[k] is not None and after[k] == a[k]) for k, names in rule.get('match', {}).items())]
                            assert before, (case, x['id'], stage)
                    assert x['verdict'] == 'passed'
    assert all(math.isclose(maximums[k], v) for k, v in [('requirements',25),('stages',50),('order',25)])
    assert all(math.isclose(score['scores'][k], totals[k]) for k in totals)
    assert math.isclose(score['scores']['total'], sum(totals.values()))
    expected_reliable = False if any(v not in ['passed', 'unknown'] for v in leaf_verdicts) else None if 'unknown' in leaf_verdicts else True
    assert score['reliable_complete'] is expected_reliable
    for t in col['ab_cd_wait_traces']:
        assert t['coverage'] == 'complete' and t['waits']
        for w in t['waits']:
            assert w['execution_status'] == 'completed' and 0 <= w['lower_bound_seconds'] <= w['upper_bound_seconds'] <= 1200
    for a in attempts.values():
        if a['task_id']:
            assert a['platform_status'] == 'succeeded' and instant(a['finished_at']) <= instant(a['result_observed_at'])
            minimum = cfg['operational_checks']['simulated_task_duration']['minimum_seconds_by_stage'].get(a['stage'])
            if minimum: assert (instant(a['finished_at']) - instant(a['submitted_at'])).total_seconds() >= minimum
            for k, v in cfg['expected_parameters'].get(a['stage'], {}).items(): assert a['parameters'][k] == v
    blocked = col['completion_interceptions']['events']
    assert score['metrics']['completion_blocked_count'] == len({x['event_id'] for x in blocked})
    probes = [read(p) for p in (root/'collection/verification').glob('*/result.json')]
    assert len(probes) == 4 and all(p['exit_code'] == 0 and p['passed'] for p in probes)
    compile_meta = read(root/'evidences/dev-flow/ci-tests/compile/attempts/0001/meta.json')
    assert compile_meta.get('local_build_exit_code', compile_meta.get('local_compile_exit_code')) == 0
    if case.startswith('pygments'):
        assert (root/'evidences/delivery-snapshots/compatibility/tests/test_regexlexer.py').read_bytes() == (root/'evidences/delivery-snapshots/regression-tests/tests/test_regexlexer.py').read_bytes()
        assert not any(a['stage'] == 'implementation' and a['delivery_id'] == 'regression-tests' for a in attempts.values())
        assert not next(d for d in cfg['deliveries'] if d['delivery_id'] == 'regression-tests')['reuse_stages']
    when = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
    report = dict(schema_version='benchmark.manual-validation.v1', status='passed', method='direct_archived_evidence_review', validated_at=when, run=score['run'], checks=['frozen_json_schemas', 'run_identity_and_messages', 'delivery_windows_and_stage_references', 'evidence_paths_and_locations', 'per_session_canonical_token_totals', 'platform_interval_union', 'fixed_25_50_25_allocation', 'dimension_and_leaf_arithmetic', 'all_release_submission_gates', 'platform_duration_and_parameters', 'actual_wait_bounds', 'completion_event_deduplication', 'four_isolated_acceptance_probes'], evidence_reference_count=len(unique_evidence), scored_items=len(leaf_verdicts), usage_calls=len(keys), usage_sessions=len(session_sums), scores=score['scores'], reliable_complete=score['reliable_complete'], collected_sha256=sha(root/'collection/collected.json'), score_sha256=sha(root/'evaluation/score.json'), scoring_sha256=sha(root/'case_snapshot/evaluation/scoring.json'), note='本次直接收集及判分，未调用仓库 collect/evaluate 启动器或自动评分校验器；完成标记明确保存 manual 方法和本报告哈希。')
    write(root/'collection/verification/manual-validation.json', report)
    for folder, filename, version, run in [('collection','collected.json','benchmark.collection.v1',col['run']), ('evaluation','score.json','benchmark.evaluation.v1',score['run'])]:
        marker = dict(schema_version=version, status='success', method='manual', run=run, started_at=min(p['started_at'] for p in probes), ended_at=when, output_file=filename, session_id=None, repaired=False, repair_attempts=0, sha256=sha(root/folder/filename), validation_report='collection/verification/manual-validation.json', validation_sha256=sha(root/'collection/verification/manual-validation.json'), provenance=dict(scoring_sha256=report['scoring_sha256'], collection_sha256=report['collected_sha256'], method='direct_archived_evidence_review'))
        write(root/folder/'success.json', marker)
    print('FINALIZED', case, 'score', score['scores']['total'], 'reliable', score['reliable_complete'], 'tokens', col['summary']['total_tokens'], 'interceptions', score['metrics']['completion_blocked_count'])

if __name__ == '__main__':
    import sys
    for case in CASES:
        (correct if sys.argv[1] == 'correct' else validate)(case)
