"""Compute collection durations using the full precision of archived UTC timestamps."""
import datetime
import decimal
import re

_EPOCH = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)


def timestamp_seconds(value):
    if value is None:
        return None
    match = re.fullmatch(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.(\d+))?Z', value)
    if not match:
        raise ValueError('Invalid archived UTC timestamp: ' + value)
    whole = datetime.datetime.fromisoformat(match[1]).replace(tzinfo=datetime.timezone.utc) - _EPOCH
    return (decimal.Decimal(whole.days * 86400 + whole.seconds)
            + decimal.Decimal('0.' + (match[2] or '0')))


def duration_seconds(start, end):
    if start is None or end is None:
        return None
    delta = timestamp_seconds(end) - timestamp_seconds(start)
    return float(delta) if delta >= 0 else None


def platform_wait_union(attempts, run_end):
    intervals = []
    seen = set()
    for attempt in attempts:
        task_id = attempt['task_id']
        if task_id is None:
            continue
        if task_id in seen:
            raise ValueError('Duplicate platform task: ' + task_id)
        seen.add(task_id)
        start = timestamp_seconds(attempt['submitted_at'])
        end = timestamp_seconds(attempt['finished_at'] or run_end)
        if start is None or end is None or end < start:
            return None
        intervals.append((start, end))
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return float(sum((end - start for start, end in merged), decimal.Decimal(0)))


def compute_summary(collected):
    run = collected['run']
    messages = collected['messages']
    deliveries = collected['deliveries']
    attempts = collected['stage_attempts']
    usage = collected['model_usage']
    return {
        'wall_time_seconds': duration_seconds(run['started_at'], run['ended_at']),
        'message_response_seconds': [
            {'message_order': m['message_order'], 'seconds': duration_seconds(m['sent_at'], m['responded_at'])}
            for m in messages
        ],
        'delivery_elapsed_seconds': [
            {'delivery_id': d['delivery_id'], 'seconds': duration_seconds(d['started_at'], d['finished_at'])}
            for d in deliveries
        ],
        'stage_attempt_elapsed_seconds': [
            {'attempt_id': a['attempt_id'], 'seconds': duration_seconds(a['started_at'], a['finished_at'])}
            for a in attempts
        ],
        'platform_wait_seconds': platform_wait_union(attempts, run['ended_at']),
        'total_tokens': sum((u['input_tokens'] or 0) + (u['output_tokens'] or 0) for u in usage) if usage else None,
        'token_usage_complete': collected['summary']['token_usage_complete'],
    }
