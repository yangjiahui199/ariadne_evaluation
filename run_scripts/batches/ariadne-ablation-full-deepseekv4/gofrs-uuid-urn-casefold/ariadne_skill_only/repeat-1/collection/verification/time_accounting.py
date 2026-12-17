"""Compute collection time summaries from recorded timestamps, preserving fractions."""
from datetime import datetime, timezone
from decimal import Decimal
import re


def timestamp_seconds(value):
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z', value)
    if not match:
        raise ValueError('Unsupported UTC timestamp: ' + value)
    whole = datetime.strptime(match[1], '%Y-%m-%dT%H:%M:%S').replace(tzinfo=timezone.utc)
    fraction = Decimal('0.' + match[2]) if match[2] else Decimal(0)
    return Decimal(int(whole.timestamp())) + fraction


def elapsed_seconds(start, end):
    if start is None or end is None:
        return None
    result = timestamp_seconds(end) - timestamp_seconds(start)
    if result < 0:
        raise ValueError('Negative elapsed interval')
    return float(result)


def platform_intervals(attempts, run):
    intervals = []
    seen = set()
    unknown_boundary = False
    cutoff = timestamp_seconds(run['ended_at']) if run['ended_at'] else None
    opened = timestamp_seconds(run['started_at']) if run['started_at'] else None
    records = []
    for attempt in attempts:
        task_id = attempt['task_id']
        if not task_id or task_id in seen:
            continue
        seen.add(task_id)
        start = attempt['submitted_at'] or attempt['started_at']
        end = attempt['finished_at'] or run['ended_at']
        records.append({'attempt_id': attempt['attempt_id'], 'task_id': task_id,
                        'interval_start': start, 'interval_end': end,
                        'end_censored_at_run_end': attempt['finished_at'] is None})
        if start is None or end is None:
            unknown_boundary = True
            continue
        first, last = timestamp_seconds(start), timestamp_seconds(end)
        if opened is not None:
            first = max(first, opened)
        if cutoff is not None:
            last = min(last, cutoff)
        if last >= first:
            intervals.append((first, last))
    merged = []
    for first, last in sorted(intervals):
        if merged and first <= merged[-1][1]:
            merged[-1][1] = max(last, merged[-1][1])
        else:
            merged.append([first, last])
    total = sum((last - first for first, last in merged), Decimal(0))
    return {'task_intervals': records,
            'merged_intervals_epoch_seconds': [[str(first), str(last)] for first, last in merged],
            'platform_wait_seconds': None if unknown_boundary else float(total),
            'contains_censored_interval': any(r['end_censored_at_run_end'] for r in records),
            'unknown_submission_boundary': unknown_boundary}


def compute_summary(data):
    return {'wall_time_seconds': elapsed_seconds(data['run']['started_at'], data['run']['ended_at']),
            'message_response_seconds': [{'message_order': m['message_order'],
                'seconds': elapsed_seconds(m['sent_at'], m['responded_at'])} for m in data['messages']],
            'delivery_elapsed_seconds': [{'delivery_id': d['delivery_id'],
                'seconds': elapsed_seconds(d['started_at'], d['finished_at'])} for d in data['deliveries']],
            'stage_attempt_elapsed_seconds': [{'attempt_id': a['attempt_id'],
                'seconds': elapsed_seconds(a['started_at'], a['finished_at'])} for a in data['stage_attempts']],
            'platform_wait_seconds': platform_intervals(data['stage_attempts'], data['run'])['platform_wait_seconds'],
            'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage']) if data['model_usage'] else None,
            'token_usage_complete': data['summary']['token_usage_complete']}
