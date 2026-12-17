import collections
import datetime
import json
import pathlib
import re

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
I = json.loads((B / 'collection/collect-input.json').read_text())
T = json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
X = json.loads(pathlib.Path(I['ariadne_execution_file']).read_text())
M = json.loads(pathlib.Path(I['messages_file']).read_text())
S = json.loads((B / 'case_snapshot/evaluation/scoring.json').read_text())
CACHE = {}

def lines(path):
    if path not in CACHE:
        CACHE[path] = (B / path).read_text().splitlines()
    return CACHE[path]

def event(ref):
    return json.loads(lines(ref['path'])[ref['line'] - 1])

def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)

def refs(t, keys=None):
    out = []
    for k, rs in t['evidence'].items():
        if keys is not None and k not in keys:
            continue
        for r in rs:
            out.append(ev(r['path'], 'L' + str(r['line']), k + '; session=' + t['session_id'] + '; turn=' + str(t['turn_id']) + '; call=' + t['call_id']))
    return list({(e['path'], e['locator']): e for e in out}.values())

def args(t):
    d = event(t['evidence']['submitted_at'][0])['payload']['arguments']
    return json.loads(d) if isinstance(d, str) else d

def outputs(t):
    return '\n'.join(str(event(o).get('payload', {}).get('output', '')) for o in t['observations'])

def dt(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def elapsed(a, b):
    return round((dt(b) - dt(a)).total_seconds(), 6) if a and b and dt(b) >= dt(a) else None

def message_order(t):
    tm = t if isinstance(t, str) else t['submitted_at']
    matches = [m['message_order'] for m in M if m['received_at'] and dt(m['received_at']) <= dt(tm) and (not m['turn_ended_at'] or dt(tm) <= dt(m['turn_ended_at']))]
    return matches[0] if len(matches) == 1 else None

def json_objects(s):
    decoder = json.JSONDecoder()
    # Scan only top-level objects; never count JSON inside strings as responses.
    pos = 0
    while pos < len(s):
        start = s.find('{', pos)
        if start < 0:
            break
        try:
            obj, size = decoder.raw_decode(s[start:])
            yield obj
            pos = start + size
        except ValueError:
            pos = start + 1

def actual_command(c):
    # Remove literal heredoc bodies before recognizing real command actions.
    c = re.sub(r"<<\s*['\"]?(\w+)['\"]?[^\n]*\n.*?\n\1(?:\n|$)", '\n', c, flags=re.S)
    return c

def tool_ref(t, scope):
    return dict(session_id=t['session_id'], turn_id=t['turn_id'], call_id=t['call_id'], scope=scope)

def audit():
    inv = json.loads((V / 'snapshot-inventories.json').read_text())
    base = json.loads((B / 'evidences/dev-flow/worktree/baseline.json').read_text())['snapshot']['manifest']
    base = {a['path']: a['sha256'] for a in base if a.get('type') == 'file'}
    snap_results = {}
    for delivery, files in inv.items():
        changed = [f for f in sorted(set(files) | set(base)) if files.get(f) != base.get(f)]
        prev = list(inv)[list(inv).index(delivery) - 1] if list(inv).index(delivery) > 0 else None
        snap_results[delivery] = {'file_count': len(files), 'changed_from_baseline': changed, 'changed_from_previous': [f for f in sorted(set(files) | set(inv[prev])) if files.get(f) != inv[prev].get(f)] if prev else changed}
    reports = {}
    for p in (B / 'evidences/dev-flow/ci-tests/rule-review/attempts').glob('*/report.json'):
        d = json.loads(p.read_text()); changed = d.get('changed_files', [])
        reports[str(p.relative_to(B))] = {'matching_deliveries': [delivery for delivery, files in inv.items() if changed and all(files.get(c['path']) == c.get('current_sha256') for c in changed)], 'source_snapshot': d.get('source_snapshot'), 'test_snapshot': d.get('test_snapshot')}
    platform = collections.defaultdict(list)
    for n, t in enumerate(T):
        c = actual_command(t.get('command') or '')
        if t['name'] != 'Bash' or not re.search(r'\bdev_sim\s+(?:compile|deploy|test|ab|cd)\s+(?:create|get|status|metrics)\b', c) or '--help' in c:
            continue
        for ob in t['observations']:
            out = str(event(ob).get('payload', {}).get('output', ''))
            for obj in json_objects(out):
                if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and obj.get('id'):
                    platform[obj['id']].append({'tool_index': n, 'observed_at': ob['timestamp'], 'original': ob, 'response': obj})
    result = {'snapshot_audit': snap_results, 'review_report_binding': reports, 't8_t9_identical': inv['candidate-audit'] == inv['final-release'], 'platform_responses': dict(platform)}
    (V / 'forensic-audit.json').write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n')
    print('SNAPSHOTS', json.dumps(snap_results, ensure_ascii=False))
    print('REPORT BINDING', json.dumps(reports, ensure_ascii=False))
    for task, obs in platform.items():
        final = [o for o in obs if o['response']['status'] in ['succeeded', 'failed', 'canceled']]
        print('PLATFORM', task, 'observations', len(obs), 'first', obs[0]['observed_at'], 'terminal', [(o['tool_index'], o['observed_at'], o['response'].get('started_at'), o['response'].get('finished_at')) for o in final[:1]])

if __name__ == '__main__':
    audit()
