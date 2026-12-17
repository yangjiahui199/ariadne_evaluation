import datetime
import hashlib
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'schema-libs'))
import jsonschema

run = HERE.parent.parent
output = HERE / 'candidate.json'

def no_duplicates(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError('Duplicate JSON key: ' + k)
        result[k] = v
    return result

data = json.loads(output.read_text(), object_pairs_hook=no_duplicates,
                  parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
schema = json.loads((run / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
errors = [{'path': list(e.path), 'message': e.message} for e in validator.iter_errors(data)]
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
issues = []
missing = []
origin_issues = []
parse = lambda t: datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))
if len(attempts) != len(data['stage_attempts']):
    issues.append('Duplicate attempt ID')
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
if len(tasks) != len(set(tasks)):
    issues.append('Duplicate platform task')
for a in attempts.values():
    times = [a[k] for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at'] if a[k]]
    if any(parse(x) > parse(y) for x, y in zip(times, times[1:])):
        issues.append({'attempt_time_order': a['attempt_id'], 'times': times})
    if a['result_observed_at'] and parse(a['result_observed_at']) > parse(data['run']['ended_at']):
        issues.append({'past_run_cutoff': a['attempt_id']})
for delivery in data['deliveries']:
    for ref in delivery['stage_refs']:
        a = attempts.get(ref['attempt_id'])
        if a is None or (ref['use'] == 'current' and a['delivery_id'] != delivery['delivery_id']):
            issues.append({'invalid_ref': ref['attempt_id']})
    for k in ['snapshot_at', 'finished_at']:
        if delivery[k] and not (parse(delivery['window_opened_at']) <= parse(delivery[k]) <= parse(delivery['cutoff_at'])):
            issues.append({'delivery_time': delivery['delivery_id'], 'field': k})
for trace in data['ab_cd_wait_traces']:
    if attempts[trace['attempt_id']]['task_id'] != trace['task_id']:
        issues.append({'trace_task': trace['task_id']})
    for wait in trace['waits']:
        lower, upper = wait['lower_bound_seconds'], wait['upper_bound_seconds']
        if lower is not None and upper is not None and lower > upper:
            issues.append({'wait_bounds': wait['wait_id']})
for usage in data['model_usage']:
    if not usage['evidence']:
        issues.append('Missing usage evidence')
keys = [(u['session_id'], u['call_id']) for u in data['model_usage']]
if len(keys) != len(set(keys)):
    issues.append('Duplicate usage call')

def walk(o):
    if isinstance(o, dict):
        if set(['path', 'locator', 'origin', 'note']) <= o.keys():
            resolved = (run / o['path']).resolve()
            if not resolved.exists():
                missing.append(o['path'])
            if o['origin'] == 'run' and not resolved.is_relative_to((run / 'evidences').resolve()):
                origin_issues.append({'non_runtime_evidence_marked_as_runtime': o['path']})
            if o['origin'] == 'collector' and not resolved.is_relative_to(HERE):
                origin_issues.append({'collector_evidence_outside_verification': o['path']})
        for v in o.values():
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)

walk(data)
report = {'schema_valid': not errors, 'schema_errors': errors, 'reference_time_issues': issues,
          'evidence_origin_issues': origin_issues,
          'missing_evidence': sorted(set(missing)), 'unique_task_ids': len(tasks),
          'unique_attempt_ids': len(attempts), 'unique_usage_calls': len(keys),
          'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'output_bytes': output.stat().st_size}
(HERE / 'validation-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
assert not errors and not issues and not missing and not origin_issues
