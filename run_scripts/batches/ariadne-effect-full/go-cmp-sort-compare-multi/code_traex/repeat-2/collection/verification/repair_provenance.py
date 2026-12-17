import json
import pathlib

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
entry = R / 'collection/collect-input.json'
i = json.load(entry.open())
output = pathlib.Path(i['output_file'])
o = json.load(output.open())
provenance_path = V / 'delivery-input-provenance.json'
provenance = {
    'source_input': 'collection/collect-input.json',
    'description': '入口提供给收集 Agent 的交付定位元数据，仅按原值留存；此收集期工件不属于原始运行证据。',
    'delivery_snapshots': i['delivery_snapshots'],
}
provenance_path.write_text(json.dumps(provenance, ensure_ascii=False, indent=2) + '\n')
changes = []
def repair(value, location='$'):
    if isinstance(value, dict):
        if value.get('path') == 'collection/collect-input.json' and 'origin' in value:
            old = dict(value)
            value['path'] = str(provenance_path.relative_to(R))
            value['origin'] = 'collector'
            value['note'] = '收集期留存的入口交付定位元数据，字段按入口原值复制；运行时事实另由 messages.json、交付归档和会话快照响应支持。'
            changes.append({'location': location, 'before': old, 'after': dict(value)})
        for key, child in value.items():
            repair(child, location + '.' + key)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            repair(child, location + '[' + str(index) + ']')
repair(o)
assert len(changes) == 7
output.write_text(json.dumps(o, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
(V / 'provenance-repair-log.json').write_text(json.dumps({
    'diagnostic_source': 'collection/validation-error.json',
    'output_file': str(output.relative_to(R)),
    'changes': changes,
    'fact_fields_changed': False,
}, ensure_ascii=False, indent=2) + '\n')
# Keep the local collection generator consistent with the repaired candidate.
p = V / 'collect_run.py'
s = p.read_text()
old = "ev('collection/collect-input.json',f'$.delivery_snapshots[{n}]','交付快照定位和运行时确认时间；archive_tree_sha256 不替代运行时源指纹。')"
new = "ev('collection/verification/delivery-input-provenance.json',f'$.delivery_snapshots[{n}]','收集期留存的入口交付定位元数据，字段按入口原值复制；运行时事实另由 messages.json、交付归档和会话快照响应支持。','collector')"
assert s.count(old) == 1
p.write_text(s.replace(old, new))
print('Repaired provenance references:', len(changes))
print('Runtime identity, timestamps, statuses and results unchanged.')
