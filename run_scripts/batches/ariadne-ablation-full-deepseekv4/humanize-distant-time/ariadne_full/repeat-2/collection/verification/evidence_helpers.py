import json
import re
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parents[2]
VER = Path(__file__).resolve().parent
ENTRY = json.loads((BASE / 'collection/collect-input.json').read_text())
INDEX = json.loads(Path(ENTRY['tool_events_file']).read_text())
RECORDS = INDEX['records']
RAW = {}

def read_json(path):
    return json.loads((BASE / path).read_text())

def rows(path):
    if path not in RAW:
        RAW[path] = [json.loads(s) for s in (BASE/path).read_text().splitlines() if s]
    return RAW[path]

def at(ref):
    return rows(ref['path'])[ref['line']-1]

def evidence(path, locator, note, origin='run'):
    assert (BASE/path).is_file(), path
    if origin == 'run':
        rel = (BASE/path).resolve().relative_to(BASE.resolve()).as_posix()
        assert not rel.startswith(('collection/', 'case_snapshot/')), ('non-runtime evidence marked as runtime', path)
    elif origin == 'collector':
        assert (BASE/path).resolve().is_relative_to(VER.resolve()), ('independent evidence outside verification', path)
    return {'path':path, 'locator':locator, 'origin':origin, 'note':note}

def tool_evidence(i, note, fields=None):
    r = RECORDS[i]
    out = []
    seen = set()
    for k in fields or ['submitted_at','started_at','finished_at','result_observed_at']:
        for e in r['evidence'].get(k,[]):
            key = (e['path'],e['line'])
            at(e)  # verify the actual line exists
            if key not in seen:
                seen.add(key)
                out.append(evidence(e['path'],f"L{e['line']}",f"{note} ({k}; session={r['session_id']}, turn={r['turn_id']}, call={r['call_id']})"))
    return out

def output(i):
    refs = RECORDS[i]['evidence'].get('result_observed_at',[])
    return '\n'.join(str(at(e)['payload'].get('output','')) for e in refs)

def clean(s):
    return re.sub(r'\x1b\[[0-9;]*m','',s)

def arguments(i):
    e = RECORDS[i]['evidence']['submitted_at'][0]
    return json.loads(at(e)['payload'].get('arguments','{}'))

def ref(i, scope):
    r = RECORDS[i]
    return {k:r[k] for k in ['session_id','turn_id','call_id']} | {'scope':scope}

def interval(i):
    r = RECORDS[i]
    return {k:r.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def seconds(a,b):
    return round((dt(b)-dt(a)).total_seconds(),9) if a and b else None

def ms_time(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def platform_objects(s):
    decoder = json.JSONDecoder()
    out = []
    pos = 0
    while pos < len(s):
        start=s.find('{',pos)
        if start < 0:break
        try:
            obj,n=decoder.raw_decode(s[start:]);pos=start+n
            if isinstance(obj,dict) and obj.get('kind') in ['compile','deploy','test','ab','cd'] and 'id' in obj:out.append(obj)
        except ValueError:pos=start+1
    return out
