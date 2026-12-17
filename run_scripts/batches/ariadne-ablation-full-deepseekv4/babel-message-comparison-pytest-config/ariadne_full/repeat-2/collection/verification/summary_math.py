"""Compute all collection summary fields from recorded facts, preserving fractional seconds."""
import re
from datetime import datetime,timezone
from decimal import Decimal

def epoch_seconds(value):
    if value is None:
        return None
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',value)
    if match is None:
        raise ValueError('Invalid UTC timestamp: '+value)
    whole=int(datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc).timestamp())
    return Decimal(whole)+Decimal('0.'+(match[2] or '0'))

def elapsed(start,end):
    if start is None or end is None:
        return None
    seconds=epoch_seconds(end)-epoch_seconds(start)
    if seconds<0:
        raise ValueError('Reversed interval')
    return float(seconds)

def platform_intervals(data):
    intervals=[]
    ids=set()
    for attempt in data['stage_attempts']:
        if attempt['task_id'] is None:
            continue
        if attempt['task_id'] in ids:
            raise ValueError('Duplicate platform task ID: '+attempt['task_id'])
        ids.add(attempt['task_id'])
        if attempt['submitted_at'] is None:
            return None
        # The documented interval begins at the original submission function_call.
        # platform_created_at is preserved as a separate platform fact.
        start=max(epoch_seconds(attempt['submitted_at']),epoch_seconds(data['run']['started_at']))
        end=epoch_seconds(attempt['finished_at'] or data['run']['ended_at'])
        end=min(end,epoch_seconds(data['run']['ended_at']))
        if end<start:
            raise ValueError('Reversed platform interval: '+attempt['task_id'])
        intervals.append((start,end))
    merged=[]
    for start,end in sorted(intervals):
        if merged and start<=merged[-1][1]:
            merged[-1]=(merged[-1][0],max(end,merged[-1][1]))
        else:
            merged.append((start,end))
    return merged

def compute_summary(data,token_usage_complete):
    intervals=platform_intervals(data)
    usage=data['model_usage']
    known_tokens=[x['input_tokens']+x['output_tokens'] for x in usage if x['input_tokens'] is not None and x['output_tokens'] is not None]
    return {
        'wall_time_seconds':elapsed(data['run']['started_at'],data['run']['ended_at']),
        'message_response_seconds':[{'message_order':x['message_order'],'seconds':elapsed(x['sent_at'],x['responded_at'])} for x in data['messages']],
        'delivery_elapsed_seconds':[{'delivery_id':x['delivery_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in data['deliveries']],
        'stage_attempt_elapsed_seconds':[{'attempt_id':x['attempt_id'],'seconds':elapsed(x['started_at'],x['finished_at'])} for x in data['stage_attempts']],
        'platform_wait_seconds':None if intervals is None else float(sum((end-start for start,end in intervals),Decimal(0))),
        'total_tokens':sum(known_tokens) if known_tokens else None,
        'token_usage_complete':token_usage_complete,
    }
