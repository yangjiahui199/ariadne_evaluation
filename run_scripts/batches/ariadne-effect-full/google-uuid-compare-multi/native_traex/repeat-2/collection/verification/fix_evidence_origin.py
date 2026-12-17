import json
import pathlib
from copy import deepcopy

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
entry = json.loads((B / 'collection/collect-input.json').read_text())
archive = json.loads((B / 'evidences/collect-input.json').read_text())
assert entry['run'] == archive['run']
assert entry['delivery_snapshots'] == archive['delivery_snapshots']
output = pathlib.Path(entry['output_file'])
before = json.loads(output.read_text())
after = deepcopy(before)
changes = []
for i, delivery in enumerate(after['deliveries']):
    for j, evidence in enumerate(delivery['evidence']):
        if evidence['path'] == 'collection/collect-input.json':
            assert evidence['origin'] == 'run'
            evidence['path'] = 'evidences/collect-input.json'
            changes.append(f'$.deliveries[{i}].evidence[{j}].path')
assert len(changes) == 7
restored = deepcopy(after)
for delivery in restored['deliveries']:
    for evidence in delivery['evidence']:
        if evidence['path'] == 'evidences/collect-input.json':
            evidence['path'] = 'collection/collect-input.json'
assert restored == before, 'Only the seven evidence paths may change'
output.write_text(json.dumps(after, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
(V / 'evidence-origin-correction.log').write_text(
    'Archived runtime input and collection entry have identical run and delivery_snapshots metadata.\n'
    'Changed seven evidence paths from collection/collect-input.json to evidences/collect-input.json.\n'
    'All other candidate values remain identical.\n' + '\n'.join(changes) + '\n'
)
print(f'Updated {len(changes)} runtime evidence references in {output}')
