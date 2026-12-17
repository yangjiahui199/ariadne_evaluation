import json
from pathlib import Path

RUN = Path(__file__).resolve().parents[2]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
RECORDS = json.loads((RUN / 'collection/tool-events.json').read_text())['records']
CACHE = {}

def raw(path, line):
    if path not in CACHE:
        CACHE[path] = (RUN / path).read_text().splitlines()
    return json.loads(CACHE[path][line - 1])

def call_raw(i, field):
    return [raw(q['path'], q['line']) for q in RECORDS[i]['evidence'].get(field, [])]

def output(i):
    return '\n'.join(str(d['payload'].get('output', '')) for d in call_raw(i, 'result_observed_at'))

def args(i):
    return [json.loads(d['payload']['arguments']) for d in call_raw(i, 'submitted_at')]

def command_events(i):
    return [d['payload'] for d in call_raw(i, 'started_at') if d['payload'].get('type') == 'item_completed']

def platform(i):
    result = []
    for line in output(i).splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if isinstance(d, dict) and d.get('id') and d.get('kind'):
            result.append(d)
    return result

if __name__ == '__main__':
    import sys
    for i in map(int, sys.argv[1:]):
        c = RECORDS[i]
        print('\nCALL', i, c['call_id'], c.get('command'))
        print('TIMES', {k: c.get(k) for k in ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']})
        print('CONFLICTS', c.get('conflicts'))
        print('OUTPUT', output(i))
