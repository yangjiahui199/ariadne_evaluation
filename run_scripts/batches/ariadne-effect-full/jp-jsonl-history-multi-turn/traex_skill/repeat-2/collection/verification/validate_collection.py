import collections
import hashlib
import json
from pathlib import Path
import re

import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
config = json.loads((B / 'collection/collect-input.json').read_text())
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
scoring = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
path = Path(config['output_file'])

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, 'Duplicate JSON key: ' + key
        result[key] = value
    return result

def reject_constant(value):
    raise AssertionError('Non-JSON number: ' + value)

out = json.loads(path.read_text(), object_pairs_hook=unique_object, parse_constant=reject_constant)
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run'] == config['run']
assert [m['message_order'] for m in out['messages']] == list(range(1, 10))
assert {d['delivery_id'] for d in out['deliveries']} == {d['delivery_id'] for d in scoring['deliveries']}
expected_checks = {(d['delivery_id'], rid) for d in scoring['deliveries'] for rid in d['requirement_ids']}
actual_checks = [(r['delivery_id'], r['requirement_id']) for r in out['requirement_checks']]
assert set(actual_checks) == expected_checks and len(actual_checks) == len(expected_checks)
attempts = {a['attempt_id']: a for a in out['stage_attempts']}
assert len(attempts) == len(out['stage_attempts'])
for d in out['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
            assert ref['reused_at'] is None
for t in out['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert (a['task_id'], a['stage']) == (t['task_id'], t['stage'])
    assert len({w['wait_id'] for w in t['waits']}) == len(t['waits'])
    for w in t['waits']:
        if w['lower_bound_seconds'] is not None and w['upper_bound_seconds'] is not None:
            assert w['lower_bound_seconds'] <= w['upper_bound_seconds']
task_ids = [a['task_id'] for a in out['stage_attempts'] if a['task_id']]
assert len(task_ids) == len(set(task_ids)) == 6
evidence_count = 0
evidence_paths = set()
line_counts = {}

def walk(value):
    global evidence_count
    if isinstance(value, dict):
        if set(value) == {'path', 'locator', 'origin', 'note'}:
            evidence_count += 1
            p = Path(value['path'])
            p = p if p.is_absolute() else B / p
            assert p.is_file(), 'Missing evidence: ' + str(p)
            evidence_paths.add(str(p.relative_to(B)))
            if value['origin'] == 'collector':
                assert p.is_relative_to(V), 'Collector evidence outside verification'
            elif value['origin'] == 'run':
                assert p.resolve().is_relative_to((B / 'evidences').resolve()), 'Non-runtime evidence marked as runtime: ' + str(p)
            loc = value['locator'] or ''
            if re.fullmatch(r'L\d+(?:-L?\d+)?', loc):
                if p not in line_counts:
                    line_counts[p] = len(p.read_text(errors='replace').splitlines())
                for n in re.findall(r'\d+', loc):
                    assert int(n) <= line_counts[p], 'Invalid evidence line: ' + str(p) + ':' + loc
        for child in value.values():
            walk(child)
    elif isinstance(value, list):
        for child in value:
            walk(child)

walk(out)
copy_checks = []
for n, snap in enumerate(config['delivery_snapshots'][:7], 2):
    original, copied = B / snap['path'], V / ('round-' + str(n))
    checked = 0
    for p in original.rglob('*'):
        if p.is_file():
            dest = copied / p.relative_to(original)
            assert dest.is_file() and hashlib.sha256(p.read_bytes()).digest() == hashlib.sha256(dest.read_bytes()).digest(), 'Candidate copy differs: ' + str(p)
            checked += 1
    copy_checks.append({'round': n, 'source_path': snap['path'], 'files_compared_equal': checked})
assert not (B / 'case_snapshot/evaluation/__pycache__').exists()
usage_keys = [(u['session_id'], u['call_id']) for u in out['model_usage']]
assert len(usage_keys) == len(set(usage_keys))
assert sum(u['input_tokens'] + u['output_tokens'] for u in out['model_usage']) == out['summary']['total_tokens']
report = {'schema_validation': 'passed', 'duplicate_keys_check': 'passed', 'nonfinite_numbers_check': 'passed', 'run_identity_matches_input': True, 'delivery_requirement_coverage': 'passed', 'stage_reference_integrity': 'passed', 'platform_task_deduplication': 'passed', 'evidence_reference_count': evidence_count, 'distinct_evidence_files': len(evidence_paths), 'all_evidence_paths_and_line_locators_valid': True, 'evidence_origin_boundaries': 'passed', 'candidate_copy_content_checks': copy_checks, 'case_import_cache_restored': True, 'token_deduplication_and_sum': 'passed', 'completion_marker_created': False, 'output_file': str(path.relative_to(B)), 'output_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
(V / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(report, ensure_ascii=False))
