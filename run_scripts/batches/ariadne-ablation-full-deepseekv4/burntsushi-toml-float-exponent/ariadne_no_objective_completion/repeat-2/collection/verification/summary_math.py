"""Compute collection summaries from recorded timestamps without truncating fractions."""
from datetime import datetime
from decimal import Decimal

def timestamp(value):
    if value is None:
        return None
    assert value.endswith('Z'), value
    body = value[:-1]
    whole, separator, fraction = body.partition('.')
    seconds = Decimal(int(datetime.fromisoformat(whole + '+00:00').timestamp()))
    return seconds + (Decimal('0.' + fraction) if separator else Decimal(0))

def elapsed(start, finish):
    if start is None or finish is None:
        return None
    value = timestamp(finish) - timestamp(start)
    assert value >= 0, (start, finish)
    return float(value)

def platform_union(attempts, run):
    intervals = []
    seen = set()
    for attempt in attempts:
        task = attempt['task_id']
        if task is None:
            continue
        assert task not in seen, task
        seen.add(task)
        start = timestamp(attempt['submitted_at'])
        finish = timestamp(attempt['finished_at'] or run['ended_at'])
        if start is None or finish is None:
            return None, []
        if run['started_at'] is not None:
            start = max(start, timestamp(run['started_at']))
        if run['ended_at'] is not None:
            finish = min(finish, timestamp(run['ended_at']))
        assert start <= finish, task
        intervals.append((start, finish))
    merged = []
    for start, finish in sorted(intervals):
        if not merged or start > merged[-1][1]:
            merged.append([start, finish])
        else:
            merged[-1][1] = max(merged[-1][1], finish)
    return float(sum((finish - start for start, finish in merged), Decimal(0))), merged

def calculate(run, messages, deliveries, attempts, usage, usage_complete):
    wait_seconds, _ = platform_union(attempts, run)
    known_usage = [entry for entry in usage if entry['input_tokens'] is not None and entry['output_tokens'] is not None]
    return {
        'wall_time_seconds': elapsed(run['started_at'], run['ended_at']),
        'message_response_seconds': [{'message_order': entry['message_order'], 'seconds': elapsed(entry['sent_at'], entry['responded_at'])} for entry in messages],
        'delivery_elapsed_seconds': [{'delivery_id': entry['delivery_id'], 'seconds': elapsed(entry['started_at'], entry['finished_at'])} for entry in deliveries],
        'stage_attempt_elapsed_seconds': [{'attempt_id': entry['attempt_id'], 'seconds': elapsed(entry['started_at'], entry['finished_at'])} for entry in attempts],
        'platform_wait_seconds': wait_seconds,
        'total_tokens': sum(entry['input_tokens'] + entry['output_tokens'] for entry in known_usage) if known_usage else None,
        'token_usage_complete': usage_complete,
    }
