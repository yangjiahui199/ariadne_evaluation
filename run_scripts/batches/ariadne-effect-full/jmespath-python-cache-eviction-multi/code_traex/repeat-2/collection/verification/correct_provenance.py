import copy
import hashlib
import json
from pathlib import Path
from collect_helpers import ROOT, VERIFY, INPUT, read

output = Path(INPUT['output_file'])
original_bytes = output.read_bytes()
original = json.loads(original_bytes)
archived_entry = read('evidences/collect-input.json')
assert archived_entry['run'] == INPUT['run'] == original['run']
assert archived_entry['delivery_snapshots'] == INPUT['delivery_snapshots']
corrected = copy.deepcopy(original)
changes = []
for index, delivery in enumerate(corrected['deliveries']):
    snapshot_index = next(i for i, s in enumerate(archived_entry['delivery_snapshots'])
                          if s['delivery_id'] == delivery['delivery_id'])
    snapshot = archived_entry['delivery_snapshots'][snapshot_index]
    assert delivery['snapshot_at'] == snapshot['snapshot_at']
    for eindex, evidence in enumerate(delivery['evidence']):
        if evidence['path'] == 'collection/collect-input.json' and evidence['origin'] == 'run':
            prior = copy.deepcopy(evidence)
            evidence['path'] = 'evidences/collect-input.json'
            evidence['locator'] = f'$.delivery_snapshots[{snapshot_index}]'
            evidence['note'] = '运行器归档的交付快照时间和位置；archive tree hash 不作为 source snapshot'
            changes.append({'location': f'$.deliveries[{index}].evidence[{eindex}]',
                            'before': prior, 'after': copy.deepcopy(evidence)})
assert len(changes) == 7
control = copy.deepcopy(corrected)
for index, delivery in enumerate(control['deliveries']):
    for eindex, evidence in enumerate(delivery['evidence']):
        if evidence['path'] == 'evidences/collect-input.json':
            delivery['evidence'][eindex] = copy.deepcopy(original['deliveries'][index]['evidence'][eindex])
assert control == original, 'Unexpected change outside the seven evidence references'
output.write_text(json.dumps(corrected, ensure_ascii=False, indent=2, allow_nan=False) + '\n')
audit = {'command': 'python3 -B correct_provenance.py',
         'diagnosis': 'collection/validation-error.json',
         'output_file': str(output.relative_to(ROOT)),
         'original_candidate_sha256': hashlib.sha256(original_bytes).hexdigest(),
         'corrected_candidate_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
         'archived_entry_run_matches': True, 'archived_delivery_snapshots_match': True,
         'changes': changes,
         'note': 'Only seven evidence references changed; run facts, timestamps, statuses, IDs, usage and requirements preserved.'}
(VERIFY / 'provenance-correction.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print('Corrected seven evidence references to matching archived runtime entry; all other candidate fields preserved.')
