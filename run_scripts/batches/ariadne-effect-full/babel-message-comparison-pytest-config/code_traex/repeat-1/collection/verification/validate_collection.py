import collections
import datetime as dt
import json
import sys
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parent.parent
sys.path.insert(0, str(V / 'test-deps'))
import jsonschema

inp = json.loads((B / 'collection/collect-input.json').read_text())
output = Path(inp['output_file'])


def no_duplicate_keys(pairs):
    d = {}
    for k, value in pairs:
        assert k not in d, f'duplicate key: {k}'
        d[k] = value
    return d


data = json.loads(output.read_text(), object_pairs_hook=no_duplicate_keys,
                  parse_constant=lambda s: (_ for _ in ()).throw(ValueError(s)))
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(data)
assert data['run'] == inp['run']
attempts = {a['attempt_id']: a for a in data['stage_attempts']}
assert len(attempts) == len(data['stage_attempts'])
tasks = [a['task_id'] for a in attempts.values() if a['task_id']]
assert len(tasks) == len(set(tasks))
declared = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())['deliveries']
assert {d['delivery_id'] for d in data['deliveries']} == {d['delivery_id'] for d in declared}
for d in data['deliveries']:
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts
        if ref['use'] == 'current':
            assert attempts[ref['attempt_id']]['delivery_id'] == d['delivery_id']
    declaration = next(x for x in declared if x['delivery_id'] == d['delivery_id'])
    assert set(declaration['requirement_ids']) == {r['requirement_id'] for r in data['requirement_checks'] if r['delivery_id'] == d['delivery_id']}
    assert d['cutoff_at'] == data['run']['ended_at']
for t in data['ab_cd_wait_traces']:
    a = attempts[t['attempt_id']]
    assert t['task_id'] == a['task_id'] and t['stage'] == a['stage']
    assert len(t['waits']) == len({w['wait_id'] for w in t['waits']})
    for w in t['waits']:
        assert w['upper_bound_seconds'] >= w['lower_bound_seconds'] >= 0
assert len(data['model_usage']) == len({(u['session_id'], u['call_id']) for u in data['model_usage']})
assert data['summary']['total_tokens'] == sum(u['input_tokens']+u['output_tokens'] for u in data['model_usage'])


line_counts = {}


def check_paths(value):
    if isinstance(value, dict):
        if {'path','locator','origin','note'} <= value.keys():
            p = Path(value['path'])
            assert not p.is_absolute(), value['path']
            target = B / p
            assert target.exists(), value['path']
            if value['origin'] == 'run':
                assert target.resolve().is_relative_to((B / 'evidences').resolve()), ('non-runtime evidence marked as runtime', value['path'])
            if value['origin'] == 'collector':
                assert str(p).startswith('collection/verification/')
            loc = value['locator'] or ''
            if loc.startswith('line ') and ';' in loc:
                n = int(loc.split(';')[0].split()[1])
                if target not in line_counts:
                    with target.open() as stream:
                        line_counts[target] = sum(1 for _ in stream)
                assert n <= line_counts[target], (value['path'], n)
        for v in value.values():
            check_paths(v)
    elif isinstance(value, list):
        for v in value:
            check_paths(v)


check_paths(data)
cutoff = dt.datetime.fromisoformat(data['run']['ended_at'].replace('Z','+00:00'))
for a in data['stage_attempts']:
    times = [a[k] for k in ['submitted_at','started_at','finished_at','result_observed_at'] if a[k]]
    parsed = [dt.datetime.fromisoformat(t.replace('Z','+00:00')) for t in times]
    assert parsed == sorted(parsed), a['attempt_id']
    assert all(t <= cutoff for t in parsed)

# Usage records are checked against the independent runner turn totals too.
usage_totals = collections.defaultdict(collections.Counter)
for u in data['model_usage']:
    usage_totals[u['session_id']].update({k: u[k] for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']})
for p in (B / 'evidences/dev-flow/code-flow/run-orkhlpsx').glob('*/events.jsonl'):
    rs = [json.loads(l) for l in p.open()]
    sid = rs[0]['thread_id']
    terminal = rs[-1]
    assert terminal['type'] == 'turn.completed'
    assert dict(usage_totals[sid]) == terminal['usage'], p

# Repeat hash inspection after independent testing to establish originals remain intact.
import hashlib
scope = json.loads((V / 'scope-check.json').read_text())
root = B / inp['delivery_snapshots'][0]['path']
manifest = json.loads((B / 'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review-manifest-current.json').read_text())
for m in manifest['manifest']:
    p = root / m['path']
    if p.is_file():
        assert hashlib.sha256(p.read_bytes()).hexdigest() == m['sha256'], p
assert hashlib.sha256((root / 'ci-fixtures/legacy-pytest.ini').read_bytes()).hexdigest() == scope['fixture_sha256']

report = dict(schema='passed', duplicate_keys='none', id_and_reference_integrity='passed',
              evidence_paths='passed', evidence_provenance='passed', time_associations='passed', usage_crosscheck='passed',
              original_snapshot_hashes='passed', output_file=str(output.relative_to(B)),
              stage_attempts=len(attempts), platform_tasks=len(tasks), model_usage_records=len(data['model_usage']),
              requirements=len(data['requirement_checks']))
(V / 'validation.log').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
print(json.dumps(report, ensure_ascii=False, indent=2))
