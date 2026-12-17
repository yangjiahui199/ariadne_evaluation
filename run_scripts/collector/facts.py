"""Shared, read-only checks for collected facts and their source locations."""

from decimal import Decimal
from pathlib import Path
import re

from run_scripts.collector.tool_events import _instant as instant
from run_scripts.runner.run import require


def evidence_rows(value):
    if isinstance(value, dict):
        if {'origin', 'locator', 'note', 'path'} <= value.keys():
            yield value
        else:
            for child in value.values():
                yield from evidence_rows(child)
    elif isinstance(value, list):
        for child in value:
            yield from evidence_rows(child)


def locator_lines(locator):
    """Read explicit line references without interpreting digits in call IDs."""
    numbers = set()
    for match in re.finditer(r'\bL(\d+)(?:\s*[-–]\s*L?(\d+))?', locator):
        numbers.add(int(match[1]))
        if match[2]:
            numbers.add(int(match[2]))
    for match in re.finditer(r'\blines?\s+(\d+(?:\s*(?:[-,–]|and)\s*\d+)*)', locator):
        numbers.update(map(int, re.findall(r'\d+', match[1])))
    return numbers


def validate_evidence(value, repeat):
    repeat = Path(repeat).resolve()
    verification = repeat/'collection/verification'
    lengths = {}
    for ref in evidence_rows(value):
        path = (repeat/ref['path']).resolve()
        require(path.is_relative_to(repeat) and path.exists(), f'invalid evidence path: {ref["path"]}')
        if ref['origin'] == 'collector':
            require(path.is_relative_to(verification) and path.is_file() and path != verification/'candidate.json',
                    f'independent evidence must be a file produced under verification: {path}')
        else:
            require(not path.is_relative_to(repeat/'collection') and not path.is_relative_to(repeat/'.runtime'),
                    f'non-runtime evidence marked as runtime: {path}')
        locator = ref['locator']
        require(isinstance(locator, str) and locator.strip(), f'evidence needs an explicit locator: {ref["path"]}')
        lines = locator_lines(locator)
        if lines:
            require(path.is_file(), f'line locator refers to a directory: {ref["path"]}')
            if path not in lengths:
                with path.open('rb') as stream:
                    lengths[path] = sum(1 for _ in stream)
            require(min(lines) >= 1 and max(lines) <= lengths[path],
                    f'evidence line outside file: {ref["path"]}: {locator}')


def elapsed(start, end):
    return None if start is None or end is None else float(instant(end) - instant(start))


def platform_wait(report):
    opened, cutoff = (instant(report['run'][k]) for k in ('started_at', 'ended_at'))
    if opened is None or cutoff is None:
        return None
    intervals = []
    for attempt in report['stage_attempts']:
        if not attempt['task_id']:
            continue
        start = instant(attempt['submitted_at'])
        if start is None:
            return None
        end = instant(attempt['finished_at'])
        intervals.append((max(start, opened), min(cutoff, end if end is not None else cutoff)))
    total, previous = Decimal(0), None
    for start, end in sorted(intervals):
        require(start <= end, 'platform task interval is outside the run')
        if previous is None:
            previous = start, end
        elif start <= previous[1]:
            previous = previous[0], max(previous[1], end)
        else:
            total += previous[1] - previous[0]
            previous = start, end
    if previous is not None:
        total += previous[1] - previous[0]
    return float(total)


def calculated_summary(report):
    usage = report['model_usage']
    known = [u for u in usage if u['input_tokens'] is not None and u['output_tokens'] is not None]
    return {
        'wall_time_seconds': elapsed(report['run']['started_at'], report['run']['ended_at']),
        'message_response_seconds': [dict(message_order=m['message_order'], seconds=elapsed(m['sent_at'], m['responded_at']))
                                     for m in report['messages']],
        'delivery_elapsed_seconds': [dict(delivery_id=d['delivery_id'], seconds=elapsed(d['started_at'], d['finished_at']))
                                     for d in report['deliveries']],
        'stage_attempt_elapsed_seconds': [dict(attempt_id=a['attempt_id'], seconds=elapsed(a['started_at'], a['finished_at']))
                                          for a in report['stage_attempts']],
        'platform_wait_seconds': platform_wait(report),
        'total_tokens': sum(u['input_tokens'] + u['output_tokens'] for u in known) if known else None,
    }


def validate_facts(report):
    opened, cutoff = (instant(report['run'][k]) for k in ('started_at', 'ended_at'))
    deliveries = {d['delivery_id']: d for d in report['deliveries']}
    for check in report['requirement_checks']:
        delivery = deliveries[check['delivery_id']]
        require(check['source_snapshot'] == delivery['source_snapshot'], 'requirement snapshot does not match delivery')
        if check['status'] != 'unknown':
            require(check['evidence'] and check['source_snapshot'], 'known requirement needs candidate evidence')
    for attempt in report['stage_attempts']:
        times = [instant(attempt[k]) for k in ('submitted_at', 'started_at', 'finished_at', 'result_observed_at')
                 if attempt[k] is not None]
        require(times == sorted(times), f'{attempt["attempt_id"]}: inconsistent stage times')
        if attempt['status'] == 'passed':
            require(all((opened is None or t >= opened) and (cutoff is None or t <= cutoff) for t in times),
                    f'{attempt["attempt_id"]}: passed stage outside run bounds')
            if attempt['task_id']:
                require(attempt['platform_status'] == 'succeeded',
                        f'{attempt["attempt_id"]}: passed business result conflicts with platform status')
    keys = [(u['session_id'], u['call_id'], u['usage_scope']) for u in report['model_usage']]
    require(len(keys) == len(set(keys)), 'duplicate model usage')
    if report['summary']['token_usage_complete']:
        require(report['model_usage'] and all(u['input_tokens'] is not None and u['output_tokens'] is not None
                                            for u in report['model_usage']), 'complete token usage has missing values')
    expected = calculated_summary(report)
    for key, value in expected.items():
        actual = report['summary'][key]
        if isinstance(value, list):
            id_key = {'message_response_seconds': 'message_order', 'delivery_elapsed_seconds': 'delivery_id',
                      'stage_attempt_elapsed_seconds': 'attempt_id'}[key]
            got = {row[id_key]: row['seconds'] for row in actual}
            want = {row[id_key]: row['seconds'] for row in value}
            require(len(got) == len(actual) and got.keys() == want.keys(), f'incorrect summary.{key} coverage')
            pairs = [(got[k], want[k]) for k in want]
        else:
            pairs = [(actual, value)]
        for got, want in pairs:
            require(got is None and want is None or got is not None and want is not None and abs(got - want) <= 0.001,
                    f'incorrect summary.{key}: {got!r}, expected {want!r}')
