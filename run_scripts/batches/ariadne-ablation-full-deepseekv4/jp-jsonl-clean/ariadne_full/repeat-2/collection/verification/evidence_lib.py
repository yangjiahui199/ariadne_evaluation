import json, pathlib, re
from datetime import datetime, timezone
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parent
INPUT = json.load(open(HERE.parent / 'collect-input.json'))
RUN = pathlib.Path(INPUT['run_dir'])
INDEX = json.load(open(INPUT['tool_events_file']))
RECORDS = INDEX['records']
_cache = {}

def raw(path, line):
    if path not in _cache:
        _cache[path] = (RUN / path).read_text().splitlines()
    return json.loads(_cache[path][line - 1])

def evidence(path, locator, note, origin='run'):
    assert (RUN / path).exists(), path
    if origin=='collector':
        assert (RUN/path).resolve().is_relative_to(pathlib.Path(INPUT['verification_dir']).resolve()), path
    return dict(path=path, locator=locator, origin=origin, note=note)

def refs(record, fields=None):
    out = []
    for k, entries in record['evidence'].items():
        if fields is not None and k not in fields:
            continue
        for e in entries:
            ev = evidence(e['path'], f"L{e['line']}; call_id={record['call_id']}; {k}", f'原始工具事件支持 {k}；session/turn/call 三元关联')
            if ev not in out:
                out.append(ev)
    return out

def outputs(record):
    for e in record['observations']:
        v = raw(e['path'], e['line'])
        yield v['payload'].get('output',''), e, v

def args(record):
    e = record['evidence']['submitted_at'][0]
    return json.loads(raw(e['path'],e['line'])['payload']['arguments'])

def json_fragments(s):
    decoder=json.JSONDecoder()
    i=0
    while i<len(s):
        if s[i] in '{[':
            try:
                value,n=decoder.raw_decode(s[i:]);yield value;i+=n;continue
            except ValueError:
                pass
        i+=1

def dt(s):
    if s is None:return None
    return datetime.fromisoformat(re.sub(r'(\.\d{6})\d+(?=Z)',r'\1',s).replace('Z','+00:00'))

def exact_seconds(s):
    if s is None:return None
    match=re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z',s)
    if not match:raise ValueError('Invalid UTC timestamp: '+s)
    seconds=int(datetime.fromisoformat(match[1]).replace(tzinfo=timezone.utc).timestamp())
    fraction=Decimal('0.'+match[2]) if match[2] else Decimal(0)
    return Decimal(seconds)+fraction

def elapsed(start,end):
    return float(exact_seconds(end)-exact_seconds(start)) if start and end else None
