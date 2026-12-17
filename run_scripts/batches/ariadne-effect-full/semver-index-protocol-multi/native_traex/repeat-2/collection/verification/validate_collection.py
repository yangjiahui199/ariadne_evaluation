import json
from datetime import datetime
from pathlib import Path
import jsonschema

HERE = Path(__file__).resolve().parent
RUN = HERE.parent.parent
INPUT = json.loads((HERE.parent / 'collect-input.json').read_text())
RUNTIME_SOURCE_ROOTS = [(RUN / source['path']).resolve() for source in INPUT['sources']]

def strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError('duplicate JSON key: ' + key)
        result[key] = value
    return result

def reject_constant(value):
    raise ValueError('nonfinite JSON number: ' + value)

data = json.loads(Path(INPUT['output_file']).read_text(), object_pairs_hook=strict_pairs, parse_constant=reject_constant)
schema = json.loads((RUN / 'case_snapshot/evaluation/collected.schema.json').read_text())
criteria = json.loads((RUN / 'case_snapshot/evaluation/scoring.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
schema_errors = [{'path': list(e.absolute_path), 'message': e.message} for e in validator.iter_errors(data)]
issues = []

def check(condition, reason):
    if not condition: issues.append(reason)

def when(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00')) if value else None

attempts = {a['attempt_id']: a for a in data['stage_attempts']}
deliveries = {d['delivery_id']: d for d in data['deliveries']}
check(data['run'] == INPUT['run'], 'run identity or times differ from runner input')
check(len(attempts) == len(data['stage_attempts']), 'duplicate attempt IDs')
check(len(deliveries) == len(data['deliveries']), 'duplicate delivery IDs')
check(set(deliveries) == {d['delivery_id'] for d in criteria['deliveries']}, 'delivery set differs from case')
check([m['message_order'] for m in data['messages']] == criteria['sequential_message_orders'], 'planned message records missing')
check({(r['delivery_id'], r['requirement_id']) for r in data['requirement_checks']} ==
      {(d['delivery_id'], r) for d in criteria['deliveries'] for r in d['requirement_ids']}, 'requirement checks differ from case')
for d in deliveries.values():
    for key in ['started_at', 'finished_at', 'snapshot_at']:
        if d[key]: check(when(d['window_opened_at']) <= when(d[key]) <= when(d['cutoff_at']), d['delivery_id'] + ': ' + key + ' outside window')
    for ref in d['stage_refs']:
        a = attempts.get(ref['attempt_id'])
        check(a is not None, 'missing stage reference ' + ref['attempt_id'])
        if a:
            check(ref['use'] != 'current' or a['delivery_id'] == d['delivery_id'], 'current stage ref has wrong owner')
    # A turn end cannot substitute for unresolved required business completion.
    required = next(x['required_stages'] for x in criteria['deliveries'] if x['delivery_id'] == d['delivery_id'])
    if any(not any(a['stage'] == s and a['status'] == 'passed' and a['delivery_id'] == d['delivery_id'] for a in attempts.values()) for s in required):
        check(d['finished_at'] is None, 'unresolved required stage but delivery marked finished')

tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
check(len(tasks) == len(set(tasks)), 'same task counted as multiple attempts')
for a in attempts.values():
    for before, after in [('submitted_at', 'started_at'), ('started_at', 'finished_at'), ('finished_at', 'result_observed_at')]:
        if a[before] and a[after]: check(when(a[before]) <= when(a[after]), a['attempt_id'] + ': invalid chronology')
    if a['delivery_id']:
        d = deliveries[a['delivery_id']]
        for key in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
            if a[key]: check(when(d['window_opened_at']) <= when(a[key]) <= when(d['cutoff_at']), a['attempt_id'] + ': time outside delivery window')
for t in data['ab_cd_wait_traces']:
    a = attempts.get(t['attempt_id'])
    check(a and a['task_id'] == t['task_id'] and a['stage'] == t['stage'], 'wait trace does not match attempt')
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            check(w['lower_bound_seconds'] <= w['upper_bound_seconds'], 'invalid wait bounds')
calls = [(u['session_id'], u['call_id']) for u in data['model_usage']]
check(len(calls) == len(set(calls)), 'duplicate model usage call')
for u in data['model_usage']:
    check(u['cached_input_tokens'] is None or u['cached_input_tokens'] <= u['input_tokens'], 'cached tokens exceed input')
    check(u['reasoning_output_tokens'] is None or u['reasoning_output_tokens'] <= u['output_tokens'], 'reasoning tokens exceed output')
check(data['summary']['total_tokens'] == sum(u['input_tokens'] + u['output_tokens'] for u in data['model_usage']), 'token total differs from calls')
check(deliveries['candidate-audit']['source_snapshot'] == deliveries['final-release']['source_snapshot'], 'T8/T9 identities differ')

def evidence_paths(obj):
    if isinstance(obj, list):
        for item in obj: evidence_paths(item)
    elif isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            path = Path(obj['path'])
            check(not path.is_absolute(), 'evidence path is not relative to run_dir')
            check((RUN / path).exists(), 'evidence path missing: ' + obj['path'])
            if obj['origin'] == 'run':
                resolved = (RUN / path).resolve()
                check(any(resolved == source or source.is_dir() and resolved.is_relative_to(source)
                          for source in RUNTIME_SOURCE_ROOTS),
                      'non-runtime evidence marked as runtime: ' + str(resolved))
            if obj['origin'] == 'collector': check(obj['path'].startswith('collection/verification/'), 'collector evidence outside verification')
        else:
            for value in obj.values(): evidence_paths(value)

evidence_paths(data)
report = {'output_file': str(Path(INPUT['output_file']).relative_to(RUN)),
          'schema_errors': schema_errors, 'association_issues': issues,
          'message_count': len(data['messages']), 'delivery_count': len(data['deliveries']),
          'stage_attempt_count': len(data['stage_attempts']), 'requirement_check_count': len(data['requirement_checks']),
          'model_usage_call_count': len(data['model_usage'])}
(HERE / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
if schema_errors or issues: raise SystemExit(1)
