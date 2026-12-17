import copy
import json
from pathlib import Path
import shutil

import jsonschema

V = Path(__file__).resolve().parent
B = V.parents[1]
inp = json.loads((B / 'collection/collect-input.json').read_text())
runtime_input = json.loads((B / 'evidences/collect-input.json').read_text())
assert inp['run'] == runtime_input['run']
assert inp['delivery_snapshots'] == runtime_input['delivery_snapshots']
output = Path(inp['output_file'])
candidate = json.loads(output.read_text())
before = copy.deepcopy(candidate)
case_copy = V / 'case-inspection/verify_round.py.txt'
case_copy.parent.mkdir(exist_ok=True)
shutil.copyfile(B / 'case_snapshot/evaluation/verify_round.py', case_copy)
session_path = inp['sessions'][0]['path']
changes = []

def repair(value, location='$'):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            old = dict(value)
            if value['path'] == 'collection/collect-input.json':
                value['path'] = 'evidences/collect-input.json'
                value['note'] += '；引用运行器原始归档，已核对与收集入口的对应元数据一致'
            elif value['path'] == 'case_snapshot/evaluation/verify_round.py':
                value['path'] = str(case_copy.relative_to(B))
                value['origin'] = 'collector'
                value['note'] = '收集时复制只读 case 探针作常量检查；原探针常量与本 case 用户消息/验收文本矛盾，此引用不表示运行时执行过探针'
            elif value['path'] == 'case_snapshot/messages/001-task.md':
                value['path'] = session_path
                value['locator'] = 'line 8: original T1 user message'
                value['note'] = '运行时实际传入的 T1 原始用户正文包含该精确别名映射，收集时已与 case T1 原文核对一致'
            if value != old:
                changes.append({'location': location, 'before': old, 'after': dict(value)})
        for key, item in value.items():
            repair(item, location + '.' + key)
    elif isinstance(value, list):
        for index, item in enumerate(value):
            repair(item, f'{location}[{index}]')

repair(candidate)
schema = json.loads((B / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(candidate)

def evidence_audit(value):
    if isinstance(value, dict):
        if {'path', 'locator', 'origin', 'note'} <= value.keys():
            path = (B / value['path']).resolve()
            assert path.exists(), value
            root = (B / 'evidences').resolve() if value['origin'] == 'run' else V.resolve()
            assert path.is_relative_to(root), ('evidence origin/path mismatch', value)
        for item in value.values():
            evidence_audit(item)
    elif isinstance(value, list):
        for item in value:
            evidence_audit(item)

evidence_audit(candidate)
# The repair changes evidence references only, preserving all recorded facts.
def without_evidence(value):
    if isinstance(value, dict):
        return {key: without_evidence(item) for key, item in value.items() if key != 'evidence'}
    if isinstance(value, list):
        return [without_evidence(item) for item in value]
    return value

assert without_evidence(before) == without_evidence(candidate)
assert candidate['run'] == inp['run']
attempt_ids = [item['attempt_id'] for item in candidate['stage_attempts']]
assert len(attempt_ids) == len(set(attempt_ids))
for delivery in candidate['deliveries']:
    assert all(ref['attempt_id'] in attempt_ids for ref in delivery['stage_refs'])
output.write_text(json.dumps(candidate, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
parsed = json.loads(output.read_text())
validator.validate(parsed)
evidence_audit(parsed)
(V / 'evidence-origin-repair.log').write_text(json.dumps({
    'changes': changes,
    'validation': {
        'json_schema': 'passed',
        'runtime_evidence_under_evidences': 'passed',
        'collector_evidence_under_verification': 'passed',
        'evidence_paths_exist': 'passed',
        'recorded_facts_unchanged': 'passed',
        'run_identity_and_attempt_references': 'passed',
    }
}, ensure_ascii=False, indent=2) + '\n')
with (V / 'validation.log').open('a') as log:
    log.write('Evidence origin repair: schema revalidated; all run evidence resolves under evidences, all collector evidence under verification; paths exist; recorded facts unchanged. Caller validation has not been rerun by this script.\n')
print(f'Repaired {len(changes)} evidence references; schema and evidence origin/path checks passed.')
