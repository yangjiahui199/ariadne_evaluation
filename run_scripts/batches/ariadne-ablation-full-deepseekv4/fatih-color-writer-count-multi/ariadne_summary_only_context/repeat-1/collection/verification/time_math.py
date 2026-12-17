"""UTC ISO timestamps retain their recorded fractional seconds during arithmetic."""
import datetime
import re
from decimal import Decimal

def seconds_since_epoch(value):
    match = re.fullmatch(r'(.*?)(?:\.(\d+))?Z', value)
    if match is None:
        raise ValueError('Expected a UTC ISO timestamp ending in Z')
    whole = datetime.datetime.fromisoformat(match[1] + '+00:00')
    epoch = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
    delta = whole - epoch
    return Decimal(delta.days * 86400 + delta.seconds) + Decimal('0.' + (match[2] or '0'))

def interval_seconds(start, end):
    if start is None or end is None:
        return None
    return float(max(Decimal(0), seconds_since_epoch(end) - seconds_since_epoch(start)))

def union_seconds(intervals):
    merged = []
    for start, end in sorted(intervals):
        if end < start:
            raise ValueError('Interval ends before its start')
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return float(sum((end - start for start, end in merged), Decimal(0)))
