import json
import pathlib
import re
from collections import Counter

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
index = json.loads((V.parent / 'tool-events.json').read_text())
records = index['records']
cache = {}

def raw(ref):
    p = ref['path']
    if p not in cache:
        cache[p] = [json.loads(x) for x in (R / p).read_text().splitlines()]
    return cache[p][ref['line'] - 1]

def output(rec):
    values = []
    for ref in rec.get('observations', []):
        d = raw(ref)
        values.append({'timestamp': d.get('timestamp'), 'ref': ref,
                       'output': d.get('payload', {}).get('output', '')})
    return values

def objects(text):
    decoder = json.JSONDecoder()
    for match in re.finditer(r'\{', text):
        try:
            obj, _ = decoder.raw_decode(text[match.start():])
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get('id') and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd']:
            yield obj

facts = []
for i, rec in enumerate(records):
    refs = rec['evidence'].get('submitted_at', [])
    call = raw(refs[0]).get('payload', {}) if refs else {}
    args = call.get('arguments', {})
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            pass
    obs = output(rec)
    facts.append({'index': i, 'record': rec, 'arguments': args, 'outputs': obs,
                  'platform_responses': [{'timestamp': o['timestamp'], 'ref': o['ref'], 'response': obj}
                                         for o in obs if isinstance(o['output'], str)
                                         for obj in objects(o['output'])]})

(V / 'raw-facts.json').write_text(json.dumps(facts, ensure_ascii=False, indent=2) + '\n')
tasks = {}
for f in facts:
    for p in f['platform_responses']:
        tasks.setdefault(p['response']['id'], []).append({'index': f['index'], **p})
print('Platform tasks:', len(tasks))
for task, responses in tasks.items():
    terminals = [x for x in responses if x['response'].get('status') in ['succeeded', 'failed', 'canceled']]
    complete = [x for x in terminals if 'result' in x['response'] and x['response']['result']]
    print(task, 'responses', len(responses), 'first terminal',
          (terminals[0]['index'], terminals[0]['timestamp']) if terminals else None,
          'first result', (complete[0]['index'], complete[0]['timestamp']) if complete else None)

for f in facts:
    c = f['record'].get('command') or ''
    if f['record']['name'] == 'Bash' and re.search(r'(^|[;&\n])\s*go (test|build)', c):
        outs = '\n'.join(str(o['output']) for o in f['outputs'])
        print('LOCAL', f['index'], re.findall(r'(?:EXIT|exit|exit_code|TEST_EXIT|BUILD_EXIT|FUNC_EXIT|FT_EXIT)[=:](-?\d+)', outs),
              'FAIL' if re.search(r'(^|\n)FAIL', outs) else '', outs[-180:].replace('\n', ' '))

print('Non-command waits:')
for f in facts:
    if f['record']['name'] == 'Bash' and re.search(r'time\.sleep|setTimeout|\bsleep\b', f['record'].get('command') or ''):
        c = f['record'].get('command') or ''
        if not re.search(r'(^|[;&\n])\s*sleep\s+\d', c):
            print(f['index'], c[:200].replace('\n', ' '))
