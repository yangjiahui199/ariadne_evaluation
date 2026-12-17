import json, re
from pathlib import Path
from datetime import datetime, timezone
from functools import lru_cache
from decimal import Decimal
from calendar import timegm

B = Path(__file__).resolve().parents[2]
V = Path(__file__).resolve().parent
ENTRY = json.loads((B / 'collection/collect-input.json').read_text())
RECORDS = json.loads((B / 'collection/tool-events.json').read_text())['records']
EXECUTION = json.loads((V / 'ariadne-execution.json').read_text())
ROOT = 'evidences/ariadne/sessions/' + EXECUTION['session_id']

@lru_cache(maxsize=64)
def lines(path):
    return (B / path).read_text().splitlines()

def raw(ref):
    return json.loads(lines(ref['path'])[ref['line']-1])

def event(r, key):
    refs = r['evidence'].get(key, [])
    return raw(refs[0]) if refs else None

def output(r):
    x = event(r, 'result_observed_at')
    return x['payload'].get('output', '') if x else ''

def args(r):
    x = event(r, 'submitted_at')
    return json.loads(x['payload']['arguments']) if x else {}

def objects(text):
    decoder=json.JSONDecoder()
    for m in re.finditer(r'\{', text):
        try:
            obj, _ = decoder.raw_decode(text[m.start():])
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get('kind') in ['compile','deploy','test','ab','cd'] and 'id' in obj:
            yield obj

def ev(path, locator, note, origin='run'):
    return {'path':path,'locator':locator,'origin':origin,'note':note}

def refs(r, note='原始调用、CommandExecution 与执行方接收结果'):
    seen=set(); out=[]
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        for x in r['evidence'].get(key, []):
            pair=(x['path'],x['line'])
            if pair not in seen:
                seen.add(pair);out.append(ev(x['path'], f"L{x['line']}; call_id={r['call_id']}", note))
    return out

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def elapsed(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b else None

def precise_timestamp(s):
    if not s:
        return None
    match = re.fullmatch(r'(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d+))?Z', s)
    if not match:
        raise ValueError('Unsupported UTC timestamp: ' + s)
    whole = timegm(datetime.strptime(match[1], '%Y-%m-%dT%H:%M:%S').timetuple())
    return Decimal(whole) + Decimal('0.' + (match[2] or '0'))

def precise_elapsed(a,b):
    return float(precise_timestamp(b)-precise_timestamp(a)) if a and b else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def platform_inventory():
    tasks={}
    for i,r in enumerate(RECORDS):
        if 'dev_sim' not in r['command']:
            continue
        for obj in objects(output(r)):
            task=tasks.setdefault(obj['id'], {'observations':[], 'create_record':None})
            task['observations'].append({'index':i,'response':obj,'observed_at':r['result_observed_at']})
            if re.search(r'dev_sim\s+'+obj['kind']+r'\s+create\b',r['command']):
                task['create_record']=i
    for t in tasks.values():
        t['observations'].sort(key=lambda x:x['observed_at'])
    return tasks

if __name__ == '__main__':
    tasks=platform_inventory()
    (V/'platform-navigation.json').write_text(json.dumps(tasks,ensure_ascii=False,indent=2)+'\n')
    for id,t in tasks.items():
        print(id,'create',t['create_record'],'observations',len(t['observations']))
        successes=[o for o in t['observations'] if o['response']['status'] in ['succeeded','failed','canceled']]
        o=successes[0] if successes else t['observations'][-1]
        print('FIRST TERMINAL',o['index'],o['observed_at'],json.dumps(o['response'],ensure_ascii=False))
