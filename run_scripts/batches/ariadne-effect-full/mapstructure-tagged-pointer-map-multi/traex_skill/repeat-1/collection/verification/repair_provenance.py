import copy
import json
import pathlib
import sys

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
sys.path.insert(0, str(V / 'python-deps'))
import jsonschema

entry = json.loads((B / 'collection/collect-input.json').read_text())
archived = json.loads((B / 'evidences/collect-input.json').read_text())
assert entry['run'] == archived['run']
assert entry['delivery_snapshots'] == archived['delivery_snapshots']
output = pathlib.Path(entry['output_file'])
original = json.loads(output.read_text())
candidate = copy.deepcopy(original)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
changes = []
root_path = entry['sessions'][0]['path']
root_rows = [json.loads(l) for l in (B / root_path).read_text().splitlines()]
message = root_rows[491]['payload']
assert message['type'] == 'message' and message['role'] == 'user'
assert '更新用户可见的说明' in message['content'][0]['text']
assert 'mapstructure.go' in message['content'][0]['text']

def walk(value, location='$'):
    if isinstance(value, dict):
        if 'path' in value and 'origin' in value:
            before = copy.deepcopy(value)
            if value['path'] == 'collection/collect-input.json':
                assert value['origin'] == 'run'
                value['path'] = 'evidences/collect-input.json'
                value['note'] = '运行器归档的 snapshot_at 与交付快照路径；archive_tree_sha256 不直接用作源码 ID'
            elif value['path'] == 'case_snapshot/messages/007-task.md':
                assert value['origin'] == 'run'
                value['path'] = root_path
                value['locator'] = 'line 492; ordinal=' + str(root_rows[491]['ordinal'])
                value['note'] = '本轮实际投递的消息明确允许在 mapstructure.go 公开说明更新'
            if before != value:
                changes.append({'location': location, 'before': before, 'after': copy.deepcopy(value)})
        for key, item in value.items():
            walk(item, location + '.' + key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            walk(item, location + '[' + str(index) + ']')

walk(candidate)
assert len(changes) == 8
# All non-evidence facts, timestamps and judgments must be unchanged.
def without_evidence(value):
    if isinstance(value, dict):
        return {k: without_evidence(v) for k, v in value.items() if k != 'evidence'}
    if isinstance(value, list):
        return [without_evidence(v) for v in value]
    return value
assert without_evidence(original) == without_evidence(candidate)

validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(candidate)
references = []
def check_evidence(value, location='$'):
    if isinstance(value, dict):
        if 'origin' in value and 'path' in value:
            resolved = (B / value['path']).resolve()
            assert resolved.exists(), (location, value['path'])
            if value['origin'] == 'run':
                assert resolved.is_relative_to(B / 'evidences') or resolved.is_relative_to(B / 'workspace'), (location, 'non-runtime evidence marked as runtime')
            else:
                assert resolved.is_relative_to(V), (location, 'collector evidence outside verification')
            references.append(location)
        for k, v in value.items():
            check_evidence(v, location + '.' + k)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            check_evidence(v, location + '[' + str(i) + ']')
check_evidence(candidate)
attempts = {a['attempt_id']: a for a in candidate['stage_attempts']}
assert len(attempts) == len(candidate['stage_attempts'])
for delivery in candidate['deliveries']:
    for reference in delivery['stage_refs']:
        assert reference['attempt_id'] in attempts
for trace in candidate['ab_cd_wait_traces']:
    attempt = attempts[trace['attempt_id']]
    assert attempt['task_id'] == trace['task_id'] and attempt['stage'] == trace['stage']

output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
validator.validate(json.loads(output.read_text()))
report = {'output_file': str(output.relative_to(B)), 'changes': changes,
          'evidence_references_checked': len(references), 'schema_validation': 'passed',
          'provenance_validation': 'passed', 'id_references': 'passed',
          'non_evidence_facts_unchanged': True}
(V / 'provenance-repair-validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'changes'}, ensure_ascii=False))
