#!/usr/bin/env python3
"""Reconcile native calls, Ariadne cumulative records and CLI aggregates."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from contextlib import ExitStack
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from run_scripts.runner.run import obj, write_json, batch_lock
from run_scripts.runner.postprocess import file_signature

AUDIT = Path(__file__).resolve().parent
BATCHES = [ROOT/'run_scripts/batches'/n for n in ['ariadne-ablation-full-deepseekv4', 'ariadne-effect-full']]


def cumulative_deltas(records):
    sums = Counter()
    final = defaultdict(dict)
    unsupported = []
    for order, value in records:
        if not value.get('counted'):
            continue
        usage = value.get('usage') or {}
        if not all(type(usage.get(k)) is int for k in ['input_tokens', 'output_tokens']):
            unsupported.append(dict(order=order, usage_id=value.get('usage_id'), reason='missing_usage'))
            continue
        amount = usage['input_tokens'] + usage['output_tokens']
        sums[order] += amount
        sid = value.get('agent_session_id')
        if order is None or not sid or value.get('usage_scope') != 'turn_total':
            unsupported.append(dict(order=order, usage_id=value.get('usage_id'), reason='unsupported_scope'))
            continue
        final[order][sid] = amount
    previous, deltas, resets = {}, Counter(), []
    for order in sorted(final):
        for sid, amount in final[order].items():
            increment = amount - previous.get(sid, 0)
            if increment < 0:
                resets.append(dict(order=order, session_id=sid, previous=previous[sid], current=amount))
            else:
                deltas[order] += increment
            previous[sid] = amount
    return dict(record_sums=dict(sums), corrected_deltas=dict(deltas), session_final_totals=previous,
                unsupported=unsupported, counter_resets=resets)


def audit_one(root):
    root = Path(root)
    before = {n:file_signature(root/n) for n in ['collection/collected.json', 'collection/success.json', 'evaluation/score.json', 'evaluation/success.json']}
    report = obj(root/'collection/collected.json')
    known = Counter()
    for value in report['model_usage']:
        if value['input_tokens'] is not None and value['output_tokens'] is not None:
            known[value['message_order']] += value['input_tokens'] + value['output_tokens']
    runtime = []
    for parent in sorted((root/'evidences/ariadne/sessions').glob('*/session.json')):
        directory = parent.parent
        turns_path = directory/'turns.jsonl'
        orders = {v['turn_id']:v['seq'] for v in json.loads('['+','.join(turns_path.read_text().splitlines())+']')} if turns_path.exists() else {}
        path = directory/'model_usage/usage.jsonl'
        if path.exists():
            with path.open() as stream:
                for line in stream:
                    value = json.loads(line)
                    runtime.append((orders.get(value.get('turn_id')), value))
    reconciled = cumulative_deltas(runtime)
    rows = []
    for message in report['messages']:
        order = message['message_order']
        path = root/'evidences/commands'/f'turn-{order:02d}.stdout'
        aggregate, source = None, None
        if path.exists():
            try:
                value = json.loads(path.read_text())
                usage = value.get('result', {}).get('usage', value.get('usage'))
                if isinstance(usage, dict) and all(type(usage.get(k)) is int for k in ['input_tokens', 'output_tokens']):
                    aggregate = usage['input_tokens'] + usage['output_tokens']
                    source = str(path.relative_to(root))
            except (ValueError, AttributeError):
                pass
        raw_sum = reconciled['record_sums'].get(order)
        corrected = reconciled['corrected_deltas'].get(order)
        state = 'matched' if aggregate is not None and aggregate == known[order] else 'not_available' if aggregate is None else 'unresolved'
        if (aggregate is not None and raw_sum == aggregate and corrected == known[order] and
                not reconciled['unsupported'] and not reconciled['counter_resets']):
            state = 'matched' if aggregate == known[order] else 'resolved_cumulative_overcount'
        rows.append(dict(message_order=order, known_call_tokens=known[order], cli_input_plus_output=aggregate,
                         runtime_record_sum=raw_sum, runtime_deduplicated_increment=corrected,
                         state=state, cli_evidence=source))
    current = {n:file_signature(root/n) for n in before}
    if current != before:
        raise ValueError('published data changed during read-only cost audit')
    return dict(batch=root.parents[2].name, label='/'.join(root.parts[-3:]), known_tokens=report['summary']['total_tokens'],
                full_run_token_usage_complete=report['summary']['token_usage_complete'],
                unresolved_aggregate_turns=[r['message_order'] for r in rows if r['state']=='unresolved'],
                resolved_cumulative_overcount_turns=[r['message_order'] for r in rows if r['state']=='resolved_cumulative_overcount'],
                comparisons=rows, runtime=reconciled,
                scope='Read-only reconciliation; no aggregate remainder is added as a fictitious model call.')


def main():
    with ExitStack() as stack:
        for batch in BATCHES:
            stack.enter_context(batch_lock(batch, 'collect'))
            stack.enter_context(batch_lock(batch, 'score'))
        roots = [r for batch in BATCHES for r in sorted(batch.glob('*/*/repeat-*'))]
        rows = []
        with ProcessPoolExecutor(max_workers=3) as pool:
            for future in as_completed([pool.submit(audit_one, root) for root in roots]):
                row = future.result()
                rows.append(row)
                destination = AUDIT/'cost-audits'/row['batch']/row['label']/'reconciliation.json'
                destination.parent.mkdir(parents=True, exist_ok=True)
                write_json(destination, row)
                if len(rows)%50 == 0:
                    print('COST_AUDITED', len(rows), '/', len(roots), flush=True)
        write_json(AUDIT/'cost-audit-summary.json', dict(runs=len(rows),
                   complete_cost_runs=sum(r['full_run_token_usage_complete'] for r in rows),
                   cumulative_overcount_resolved_runs=sum(bool(r['resolved_cumulative_overcount_turns']) for r in rows),
                   aggregate_still_unresolved_runs=sum(bool(r['unresolved_aggregate_turns']) for r in rows),
                   details=rows))
        print('COST_DONE', len(rows), flush=True)


if __name__ == '__main__':
    main()
