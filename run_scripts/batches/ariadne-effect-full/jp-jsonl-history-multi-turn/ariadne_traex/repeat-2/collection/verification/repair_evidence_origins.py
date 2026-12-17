import copy
import datetime
import hashlib
import json
from pathlib import Path

import jsonschema

verification = Path(__file__).resolve().parent
run_dir = verification.parent.parent
entry = json.loads((run_dir / 'collection/collect-input.json').read_text())
archive_entry = json.loads((run_dir / 'evidences/collect-input.json').read_text())
assert entry['run'] == archive_entry['run']
assert entry['delivery_snapshots'] == archive_entry['delivery_snapshots']
target = Path(entry['output_file'])
original_bytes = target.read_bytes()
original = json.loads(original_bytes)
repaired = copy.deepcopy(original)
turns = next((run_dir / 'evidences/ariadne/sessions').glob('*/turns.jsonl'))
turn = json.loads(turns.read_text().splitlines()[0])
assert turn['text'] == (run_dir / 'case_snapshot/messages/001-task.md').read_text()
turns_path = str(turns.relative_to(run_dir))


def evidence_records(obj, locator='$'):
    if isinstance(obj, dict):
        if set(obj) == {'path', 'locator', 'origin', 'note'}:
            yield locator, obj
        for key, value in obj.items():
            yield from evidence_records(value, locator + '.' + key)
    elif isinstance(obj, list):
        for index, value in enumerate(obj):
            yield from evidence_records(value, f'{locator}[{index}]')


changes = []
for locator, evidence in evidence_records(repaired):
    before = dict(evidence)
    if evidence['path'] == 'collection/collect-input.json':
        assert evidence['origin'] == 'run'
        evidence['path'] = 'evidences/collect-input.json'
        evidence['note'] = '本次运行归档的入口记录；delivery_snapshots 与收集入口完全一致。snapshot_at 为运行当时采集时间，归档指纹不替代运行时源码快照。'
    elif evidence['path'] == 'case_snapshot/messages/001-task.md':
        assert evidence['origin'] == 'run'
        evidence['path'] = turns_path
        evidence['locator'] = 'line 1; $.text; turn_id=' + turn['turn_id']
        evidence['note'] = '本次运行实际归档的 T1 原始消息正文，与本 case T1 文件逐字相同；独立验收期望仍仅取该原文。'
    if evidence != before:
        changes.append({'locator': locator, 'before': before, 'after': dict(evidence)})
assert len(changes) == 13


def without_evidence(obj):
    if isinstance(obj, dict):
        return {key: without_evidence(value) for key, value in obj.items() if key != 'evidence'}
    if isinstance(obj, list):
        return [without_evidence(value) for value in obj]
    return obj


assert without_evidence(original) == without_evidence(repaired)
schema = json.loads((run_dir / 'case_snapshot/evaluation/collected.schema.json').read_text())
validator = jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker())
validator.validate(repaired)
records = list(evidence_records(repaired))
for locator, evidence in records:
    path = (run_dir / evidence['path']).resolve()
    assert path.exists(), (locator, path)
    if evidence['origin'] == 'run':
        assert path.is_relative_to((run_dir / 'evidences').resolve()), (locator, path)
    else:
        assert path.is_relative_to(verification.resolve()), (locator, path)

attempt_ids = [attempt['attempt_id'] for attempt in repaired['stage_attempts']]
assert len(attempt_ids) == len(set(attempt_ids))
for delivery in repaired['deliveries']:
    assert all(ref['attempt_id'] in attempt_ids for ref in delivery['stage_refs'])
assert repaired['run'] == entry['run']
runtime_messages = json.loads((run_dir / 'evidences/messages.json').read_text())
for message, runtime_message in zip(repaired['messages'], runtime_messages, strict=True):
    assert all(message[key] == runtime_message[key] for key in ('message_order', 'sent_at', 'received_at', 'responded_at', 'turn_ended_at'))

# Keep the existing generator consistent with the corrected runtime references.
generator = verification / 'collect_result.py'
source = generator.read_text()
old_entry = "ev('collection/collect-input.json',"
new_entry = "ev('evidences/collect-input.json',"
assert source.count(old_entry) == 1
source = source.replace(old_entry, new_entry)
old_t1 = "ev('case_snapshot/messages/001-task.md','line 1','本 case T1 原始别名表，仅用于独立构造验收期望。')"
new_t1 = "ev(" + repr(turns_path) + ",'line 1; $.text','本次运行归档的 T1 原始消息，与本 case T1 文件逐字相同；仅用于独立构造验收期望。')"
assert source.count(old_t1) == 1
source = source.replace(old_t1, new_t1)
compile(source, str(generator), 'exec')
generator.write_text(source)

target.write_text(json.dumps(repaired, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
validator.validate(json.loads(target.read_text()))
audit = {
    'output_file': str(target),
    'diagnosis': json.loads((run_dir / 'collection/validation-error.json').read_text()),
    'repaired_at': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z'),
    'candidate_before_sha256': hashlib.sha256(original_bytes).hexdigest(),
    'candidate_after_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
    'changes': changes,
    'validation': {
        'schema_valid': True,
        'all_evidence_paths_exist': True,
        'runtime_evidence_within_run_archive': True,
        'collector_evidence_within_verification_dir': True,
        'facts_unchanged': True,
        'run_and_message_times_match_runner': True,
        'attempt_ids_and_references_valid': True,
    },
}
(verification / 'origin-repair-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'output_file': str(target), 'repaired_references': len(changes), 'checked_evidence_references': len(records), 'validation': audit['validation']}, ensure_ascii=False, indent=2))
