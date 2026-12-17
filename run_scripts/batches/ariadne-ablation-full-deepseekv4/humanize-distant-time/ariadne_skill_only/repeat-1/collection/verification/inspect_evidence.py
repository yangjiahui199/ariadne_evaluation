import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
INDEX = json.loads((BASE / 'collection/tool-events.json').read_text())['records']
CACHE = {}

def raw(path, line):
    if path not in CACHE:
        CACHE[path] = (BASE / path).read_text().splitlines()
    return json.loads(CACHE[path][line - 1])

def outputs(i):
    return [(e, raw(e['path'], e['line'])) for e in INDEX[i]['evidence'].get('result_observed_at', [])]

def output(i):
    return '\n'.join(d['payload'].get('output', '') for _, d in outputs(i))

def objects(s):
    dec = json.JSONDecoder()
    pos = 0
    while pos < len(s):
        start = s.find('{', pos)
        if start < 0:
            return
        try:
            obj, end = dec.raw_decode(s[start:])
            yield obj
            pos = start + end
        except json.JSONDecodeError:
            pos = start + 1

if __name__ == '__main__':
    for i in [1, 2, 3, 10, 11, 21, 25, 26, 27, 28, 275]:
        r = INDEX[i]
        print('\nINDEX', i, r['name'])
        for e in r['evidence'].get('submitted_at', []):
            d = raw(e['path'], e['line'])
            print('CALL', e, str(d.get('payload'))[:1200])
        for e in r['evidence'].get('finished_at', []):
            print('EXECUTION', e, str(raw(e['path'], e['line']))[:1300])
        print('OUTPUT', re.sub(r'\x1b\[[0-9;]*m', '', output(i))[-2200:])
