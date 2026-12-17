import json
import pathlib
import re
from collections import Counter

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
T = json.loads((B / 'collection/tool-events.json').read_text())['records']
raw = {}
for f in (B / 'evidences/trae/sessions').rglob('*.jsonl'):
    raw[str(f.relative_to(B))] = [json.loads(x) for x in f.read_text().splitlines()]

def at(ref):
    return raw[ref['path']][ref['line'] - 1]

def objs(s):
    decoder = json.JSONDecoder()
    result = []
    pos = 0
    while pos < len(s):
        m = re.search(r'[\{\[]', s[pos:])
        if not m:
            break
        pos += m.start()
        try:
            d, size = decoder.raw_decode(s[pos:])
            result.append(d)
            pos += size
        except ValueError:
            pos += 1
    return result

audit = {'tool_calls': [], 'platform_responses': [], 'usage_records': [], 'session_usage': [], 'raw_files': list(raw), 'limitations': []}
for i, e in enumerate(T):
    refs = e['evidence'].get('submitted_at', [])
    assert refs, (i, 'no call')
    d = at(refs[0])
    p = d['payload']
    assert p['type'] == 'function_call' and p['call_id'] == e['call_id']
    args = json.loads(p.get('arguments', '{}'))
    outputs = []
    for r in e['evidence'].get('result_observed_at', []):
        d = at(r)
        p = d['payload']
        assert p['type'] == 'function_call_output' and p['call_id'] == e['call_id']
        out = p.get('output', '')
        outputs.append({'timestamp': d['timestamp'], 'path': r['path'], 'line': r['line'], 'output': out})
        if e['name'] == 'Bash' and 'dev_sim ' in e.get('command', ''):
            for o in objs(out):
                if isinstance(o, dict) and o.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and o.get('id') and o.get('status'):
                    audit['platform_responses'].append({'tool_index': i, 'observed_at': d['timestamp'], 'path': r['path'], 'line': r['line'], 'response': o})
    command_events = []
    for path, lines in [(refs[0]['path'], raw[refs[0]['path']])]:
        for lineno, d in enumerate(lines, 1):
            p = d.get('payload', {})
            item = p.get('item', {})
            if p.get('type') in ['item_started', 'item_completed'] and item.get('id') == e['call_id']:
                command_events.append({'path': path, 'line': lineno, 'timestamp': d['timestamp'], 'payload': p})
    audit['tool_calls'].append({'index': i, 'event': e, 'arguments': args, 'outputs': outputs, 'item_events': command_events})
for path, rows in raw.items():
    usage = []
    counts = []
    for lineno, d in enumerate(rows, 1):
        if d['type'] == 'token_usage_record':
            p = d['payload']
            audit['usage_records'].append({'path': path, 'line': lineno, 'timestamp': d['timestamp'], 'payload': p})
            usage.append(p)
        if d.get('payload', {}).get('type') == 'token_count':
            counts.append(d['payload']['info']['total_token_usage'])
    sums = {k: sum(u['usage'].get(k, 0) for u in usage) for k in ['input_tokens', 'output_tokens', 'cached_input_tokens', 'cache_creation_input_tokens', 'reasoning_output_tokens']}
    final = usage[-1]['thread_token_usage'] if usage else None
    audit['session_usage'].append({'path': path, 'records': len(usage), 'token_count_records': len(counts), 'sum': sums, 'final_thread_usage': final, 'matches': bool(final) and all(sums[k] == final.get(k, 0) for k in sums)})
    if final and not audit['session_usage'][-1]['matches']:
        audit['limitations'].append('Per-call usage does not match thread cumulative usage: ' + path)
(V / 'raw-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n')
print('Tool calls:', len(audit['tool_calls']), 'Platform response observations:', len(audit['platform_responses']), 'Usage records:', len(audit['usage_records']))
for task in sorted(set(x['response']['id'] for x in audit['platform_responses'])):
    responses = [x for x in audit['platform_responses'] if x['response']['id'] == task]
    full = [x for x in responses if x['response'].get('result') and x['response'].get('finished_at')]
    first = responses[0]
    last = full[0] if full else responses[-1]
    print(task, 'first', first['tool_index'], first['response']['status'], 'first_full_terminal', last['tool_index'], last['observed_at'], 'platform', last['response'].get('created_at'), last['response'].get('started_at'), last['response'].get('finished_at'), last['response'].get('result'))
print('Usage complete among archived sessions:', all(x['matches'] for x in audit['session_usage']))
print('Limitations:', audit['limitations'])
