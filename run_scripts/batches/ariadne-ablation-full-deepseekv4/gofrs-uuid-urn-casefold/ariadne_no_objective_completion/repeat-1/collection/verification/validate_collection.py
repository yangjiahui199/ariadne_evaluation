"""Read-only validation of this run's collected candidate and references."""
import hashlib
import json
import re
import sys
from pathlib import Path

V = Path(__file__).resolve().parent
sys.path.insert(0, '/data00/dev_sim_benchmark')
from run_scripts.collector.collect import indexed, make_validator, validate
from run_scripts.collector.facts import evidence_rows

entry = json.loads((V.parent / 'collect-input.json').read_text())
R = Path(entry['run_dir']).resolve()
report = json.loads(Path(entry['output_file']).read_text())
criteria_path = R / 'case_snapshot/evaluation/scoring.json'
schema_path = R / 'case_snapshot/evaluation/collected.schema.json'
criteria = json.loads(criteria_path.read_text())
schema = json.loads(schema_path.read_text())
messages = indexed(json.loads(Path(entry['messages_file']).read_text()), 'message_order')
events = json.loads(Path(entry['tool_events_file']).read_text())
references = list(evidence_rows(report))
protected = {R / e['path'] for e in references if e['origin'] == 'run'}
protected.update([V.parent / 'collect-input.json', Path(entry['tool_events_file']),
                  Path(entry['messages_file']), criteria_path, schema_path,
                  R / 'case_snapshot/evaluation/collection.json',
                  R / 'case_snapshot/evaluation/collect.md', R / 'result.json'])
hashes = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}

# Invoke the caller's complete validator, without collection or publication.
validate(report, make_validator(schema), entry['run'], messages, criteria, R,
         event_index=events)

# Verify JSON locators even for JSON documents with .stdout file names.
fields_checked = 0
for reference in references:
    for expression in reference['locator'].split(';'):
        expression = expression.strip()
        if not expression.startswith('$'):
            continue
        source = R / reference['path']
        if source.suffix == '.jsonl':
            line = re.search(r'\bL(\d+)\b', reference['locator'])
            assert line, reference
            document = json.loads(source.read_text().splitlines()[int(line.group(1)) - 1])
        else:
            document = json.loads(source.read_text())
        nodes = [document]
        parsed = ''
        for match in re.finditer(r'\.([^\.\[\]]+)|\[(\d+|\*)\]', expression[1:]):
            parsed += match.group(0)
            field, index = match.groups()
            if field:
                nodes = [node[field] for node in nodes]
            elif index == '*':
                nodes = [child for node in nodes for child in node]
            else:
                nodes = [node[int(index)] for node in nodes]
        assert parsed == expression[1:], (reference, expression)
        assert nodes, (reference, expression)
        fields_checked += 1

case = json.loads((R / 'case_snapshot/case.json').read_text())
assert {m['message_order'] for m in report['messages']} == {m['order'] for m in case['messages']}
assert len(report['deliveries']) == len(criteria['deliveries'])
assert report['run'] == entry['run']

facts = json.loads((V / 'runner-input-facts.json').read_text())
assert facts['source_sha256'] == hashlib.sha256((V.parent / 'collect-input.json').read_bytes()).hexdigest()
assert facts['run'] == entry['run']
assert facts['delivery_snapshots'] == entry['delivery_snapshots']
assert all(hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
           for path, digest in hashes.items())

# Reuse and verify the preserved independent acceptance logs; do not rerun tests.
verification = json.loads((V / 'independent-verification.json').read_text())
assert {x['name'] for x in verification} == {'probe', 'unit', 'build', 'functional'}
for check in verification:
    assert check['exit_code'] == 0
    assert 'EXIT_CODE: 0' in (R / check['log']).read_text()

result = {
    'schema_and_caller_full_validation': 'passed',
    'evidence_references_checked': len(references),
    'json_field_expressions_checked': fields_checked,
    'run_source_files_unchanged_during_validation': len(hashes),
    'all_planned_messages_deliveries_and_requirement_checks': 'passed',
    'runner_input_excerpt_and_source_fingerprint': 'passed',
    'preserved_independent_acceptance_logs': 'passed',
    'stage_attempts': len(report['stage_attempts']),
    'platform_tasks': len([a for a in report['stage_attempts'] if a['task_id']]),
    'model_usage_records': len(report['model_usage'])
}
(V / 'repair-validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
with (V / 'validation.log').open('a') as stream:
    stream.write('PASS: caller complete validator, including Schema, all source boundaries, '
                 'operational facts, original Ariadne execution and attempt timing\n')
    stream.write(f'PASS: {fields_checked} cited JSON field expressions, including original stdout\n')
    stream.write(f'PASS: {len(hashes)} original source files unchanged during validation\n')
    stream.write('PASS: all planned messages, deliveries and requirement checks; input excerpt fingerprint; preserved acceptance logs\n')
print(json.dumps(result, ensure_ascii=False, indent=2))
