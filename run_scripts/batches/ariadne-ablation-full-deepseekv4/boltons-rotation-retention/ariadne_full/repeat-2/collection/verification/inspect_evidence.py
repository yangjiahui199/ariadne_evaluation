import json
from pathlib import Path
from functools import lru_cache

BASE = Path(__file__).resolve().parents[2]
INDEX = json.loads((BASE / 'collection/tool-events.json').read_text())['records']

@lru_cache(None)
def lines(path):
    return (BASE / path).read_text().splitlines()

def raw(e):
    return json.loads(lines(e['path'])[e['line'] - 1])

def args(i):
    return json.loads(raw(INDEX[i]['evidence']['submitted_at'][0])['payload']['arguments'])

def output(i):
    es = INDEX[i]['evidence'].get('result_observed_at', [])
    return '\n'.join(str(raw(e)['payload'].get('output', '')) for e in es)

def json_objects(text):
    decoder = json.JSONDecoder()
    pos = 0
    result = []
    while pos < len(text):
        if text[pos] in '{[':
            try:
                obj, end = decoder.raw_decode(text[pos:])
                result.append(obj)
                pos += end
                continue
            except ValueError:
                pass
        pos += 1
    return result

if __name__ == '__main__':
    import sys
    for s in sys.argv[1:]:
        i = int(s)
        print('RECORD', i, INDEX[i]['name'], INDEX[i]['submitted_at'])
        print('ARGS', json.dumps(args(i), ensure_ascii=False)[:3000])
        print('OUTPUT', output(i)[:5000])
