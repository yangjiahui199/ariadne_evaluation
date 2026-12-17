import json, pathlib, re
BASE = pathlib.Path(__file__).resolve().parents[2]
V = pathlib.Path(__file__).resolve().parent
INPUT = json.loads((BASE / 'collection/collect-input.json').read_text())
INDEX = json.loads((BASE / 'collection/tool-events.json').read_text())
cache = {}
def raw(ref):
    p = ref['path']
    if p not in cache:
        cache[p] = [json.loads(l) for l in (BASE / p).read_text().splitlines()]
    return cache[p][ref['line']-1]
facts = []
for i, rec in enumerate(INDEX['records']):
    f = dict(rec, index=i)
    submits = rec['evidence'].get('submitted_at', [])
    f['arguments'] = {}
    if submits:
        a = raw(submits[0])['payload'].get('arguments', '{}')
        try: f['arguments'] = json.loads(a)
        except (ValueError, TypeError): f['arguments'] = {'raw': a}
    f['outputs'] = []
    for obs in rec.get('observations', []):
        event = raw(obs)
        f['outputs'].append(dict(obs, output=event['payload'].get('output')))
    facts.append(f)
(V/'extracted-tools.json').write_text(json.dumps(facts, ensure_ascii=False, indent=2))
print('Extracted', len(facts), 'calls from', len(cache), 'raw session files')
