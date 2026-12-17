import json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
INPUT = json.loads((B / 'collection/collect-input.json').read_text())
SCORING = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
INDEX = json.loads((B / 'collection/tool-events.json').read_text())
RECORDS = INDEX['records']
MESSAGES = json.loads((B / 'evidences/messages.json').read_text())
EXECUTION = json.loads((V / 'ariadne-execution.json').read_text())
ARIADNE = B / 'evidences/ariadne/sessions' / EXECUTION['session_id']
CACHE = {}

def lines(path):
    path = str(path)
    if path not in CACHE:
        CACHE[path] = (B / path).read_text().splitlines()
    return CACHE[path]

def event(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])

def output(i):
    refs = RECORDS[i]['evidence'].get('result_observed_at', [])
    if not refs:
        return ''
    return event(refs[-1])['payload'].get('output', '')

def arguments(i):
    ref = RECORDS[i]['evidence']['submitted_at'][0]
    args = event(ref)['payload'].get('arguments', '{}')
    return json.loads(args) if isinstance(args, str) else args

def json_objects(s):
    dec = json.JSONDecoder()
    result = []
    for line in s.splitlines():
        if line.startswith('{'):
            try:
                x, _ = dec.raw_decode(line)
                result.append(x)
            except ValueError:
                pass
    return result

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def tool_ev(i, note):
    r = RECORDS[i]
    grouped = {}
    for kind, refs in r['evidence'].items():
        for ref in refs:
            grouped.setdefault(ref['path'], {}).setdefault(ref['line'], []).append(kind)
    return [ev(p, '; '.join('L%d (%s)' % (n, ','.join(kinds)) for n, kinds in sorted(nums.items())), note + '; session_id=%s; turn_id=%s; call_id=%s' % (r['session_id'], r['turn_id'], r['call_id'])) for p, nums in grouped.items()]

def tool_ref(i, scope):
    r = RECORDS[i]
    return {k: r[k] for k in ['session_id', 'turn_id', 'call_id']} | {'scope': scope}

def dt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00')) if s else None

def elapsed(a, b):
    return round((dt(b)-dt(a)).total_seconds(), 6) if a and b else None

def iso_ms(ms):
    return datetime.fromtimestamp(ms/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z') if ms is not None else None

def message_at(t):
    if not t:
        return None
    for m in MESSAGES:
        if m['received_at'] and dt(m['received_at']) <= dt(t) and (not m['turn_ended_at'] or dt(t) <= dt(m['turn_ended_at'])):
            return m['message_order']
    return None

def source_manifest(path):
    excluded = {'.git', '.trae', '.ariadne', '.dev_sim', '.dev_sim_data', '.runtime', '__pycache__'}
    manifest = []
    for p in sorted(path.rglob('*')):
        rel = p.relative_to(path)
        if p.is_file() and not any(c in excluded for c in rel.parts):
            manifest.append({'path': rel.as_posix(), 'type': 'file', 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    return manifest

def recover_missing_outputs():
    # The public index clears outputs for two later failed background items.
    # Recover from the original session with the full session/turn/call key.
    for r in RECORDS:
        if r['result_observed_at'] is not None:
            continue
        original=r['evidence']['submitted_at'][0]['path']
        for n,line in enumerate(lines(original),1):
            x=json.loads(line)
            q=x.get('payload',{})
            if q.get('type')=='function_call_output' and q.get('call_id')==r['call_id'] and q.get('internal_chat_message_metadata_passthrough',{}).get('turn_id')==r['turn_id']:
                r['result_observed_at']=x['timestamp']
                r['evidence']['result_observed_at']=[{'path':original,'line':n}]

recover_missing_outputs()

def recover_file_change_times():
    # The public index currently extracts CommandExecution clocks. Actual
    # successful edits instead use FileChange items in the same raw session.
    for r in RECORDS:
        if r['name'] not in {'Edit','Write'}:
            continue
        original=r['evidence']['submitted_at'][0]['path']
        matches=[]
        for n,line in enumerate(lines(original),1):
            x=json.loads(line);q=x.get('payload',{});item=q.get('item',{})
            if q.get('type')=='item_completed' and q.get('turn_id')==r['turn_id'] and item.get('type')=='FileChange' and item.get('id')==r['call_id']:
                matches.append((n,q,item))
        if len(matches)!=1:
            continue
        n,q,item=matches[0]
        if q.get('started_at_ms') is not None and q.get('completed_at_ms') is not None:
            r['started_at']=iso_ms(q['started_at_ms'])
            r['finished_at']=iso_ms(q['completed_at_ms'])
            r['status']=item.get('status')
            for field in ['started_at','finished_at','status']:
                r['evidence'][field]=[{'path':original,'line':n}]

recover_file_change_times()

if __name__ == '__main__':
    for i, r in enumerate(RECORDS):
        if re.search(r'dev_sim (compile|deploy|test|ab|cd) create ', r['command']) and '--help' not in r['command']:
            print('CREATE', i, json_objects(output(i)))
    print('MANIFESTS')
    expected = json_objects(output(81))[0]
    for s in INPUT['delivery_snapshots']:
        man = source_manifest(B / s['path'])
        print(s['delivery_id'], len(man), man == expected['manifest'])
    print('COMPLETION')
    for i, l in enumerate((ARIADNE/'events.jsonl').read_text().splitlines(), 1):
        x=json.loads(l)
        if x['type'].startswith('completion_gate'):
            print(i,x['type'],x.get('status'),x.get('created_at'),x.get('completion_gate_id'),x.get('reason','')[:180])
    print('USAGE', len((ARIADNE/'model_usage/usage.jsonl').read_text().splitlines()))
