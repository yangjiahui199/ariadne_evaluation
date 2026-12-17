"""Compute evidence intervals in decimal seconds without losing timestamp precision."""
import calendar
from datetime import datetime, timezone
from decimal import Decimal
import re

def seconds(value):
    if value is None:
        return None
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', value)
    if not match:
        raise ValueError('Invalid UTC timestamp: ' + str(value))
    whole = calendar.timegm(datetime.strptime(match.group(1), '%Y-%m-%dT%H:%M:%S').timetuple())
    fraction = Decimal('0.' + match.group(2)) if match.group(2) else Decimal(0)
    return Decimal(whole) + fraction

def interval_union(intervals):
    merged = []
    for a, b in sorted(intervals):
        if a is None or b is None or b < a:
            raise ValueError('Missing or reversed interval boundary')
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged

def utc(value):
    whole = int(value)
    fraction = value - whole
    suffix = format(fraction, 'f')[1:].rstrip('0') if fraction else ''
    return datetime.fromtimestamp(whole, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S') + suffix + 'Z'
