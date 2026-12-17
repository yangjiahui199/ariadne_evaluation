import json
import re
import hashlib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
ROOT = V.parents[1]
INPUT = json.loads((V.parent / 'collect-input.json').read_text())
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
CACHE = {}

def lines(path):
    path = str(path)
    if path not in CACHE:
        CACHE[path] = [json.loads(x) for x in (ROOT / path).read_text().splitlines()]
    return CACHE[path]

def at(ref):
    return lines(ref['path'])[ref['line'] - 1]

def ev(path, locator, note, origin='run'):
    return {'path': str(path), 'locator': locator, 'origin': origin, 'note': note}

def refs(r, fields=None):
    result = []
    seen = set()
    for field in fields or ['submitted_at', 'started_at', 'finished_at', 'result_observed_at']:
        for x in r['evidence'].get(field, []):
            key = (x['path'], x['line'])
            if key not in seen:
                result.append(ev(x['path'], f"L{x['line']}", f"{field}; session={r['session_id']}, turn={r['turn_id']}, call={r['call_id']}"))
                seen.add(key)
    return result

def args(r):
    p = at(r['evidence']['submitted_at'][0])['payload']
    try:
        return json.loads(p['arguments'])
    except (KeyError, ValueError, TypeError):
        return {}

def output(r):
    result = []
    for e in r['evidence'].get('result_observed_at', []):
        p = at(e).get('payload', {})
        o = p.get('output', '')
        if isinstance(o, str):
            result.append((at(e)['timestamp'], o, e))
    return result

def ms(value):
    return datetime.fromtimestamp(value / 1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

def dt(value):
    return None if value is None else datetime.fromisoformat(value.replace('Z', '+00:00'))

def seconds(a, b):
    return None if a is None or b is None else (dt(b) - dt(a)).total_seconds()

def json_objects(text):
    decoder = json.JSONDecoder()
    result = []
    pos = 0
    while pos < len(text):
        pos = text.find('{', pos)
        if pos < 0:
            break
        try:
            d, n = decoder.raw_decode(text[pos:])
            result.append(d)
            pos += n
        except ValueError:
            pos += 1
    return result

def denumber(text):
    return '\n'.join(re.sub(r'^\s*\d+\t', '', x) for x in text.splitlines())

def build_audit():
    records = []
    conflicts = []
    for i, original in enumerate(INDEX):
        r = dict(original)
        r['index'] = i
        r['arguments'] = args(r)
        # Check original call identity and all indexed timing events.
        call = at(r['evidence']['submitted_at'][0])
        assert call['payload']['call_id'] == r['call_id']
        assert call['timestamp'] == r['submitted_at']
        for e in r['evidence'].get('started_at', []):
            d = at(e)
            payload = d['payload']
            assert payload['item']['id'] == r['call_id']
            if payload.get('started_at_ms') is not None:
                assert ms(payload['started_at_ms']) == r['started_at']
            if payload.get('completed_at_ms') is not None:
                assert ms(payload['completed_at_ms']) == r['finished_at']
        r['outputs'] = [{'observed_at': t, 'text': o, 'ref': e} for t, o, e in output(r)]
        for o in r['outputs']:
            assert at(o['ref'])['payload'].get('call_id') == r['call_id']
        records.append(r)
    edits = [r for r in records if r['name'] in ['Edit', 'Write'] and r['arguments'].get('file_path', '').endswith('/src/click/core.py')]
    first_edit = edits[0]
    manifest = json.loads((ROOT / 'case_snapshot/setups/context-replay/manifest.json').read_text())
    replay = []
    replay_audit = []
    for chunk in manifest['chunks']:
        expected = (ROOT / 'case_snapshot/setups/context-replay' / chunk['path']).read_text().splitlines()
        matching = []
        for r in records:
            if r['name'] == 'Read' and r['arguments'].get('file_path', '').endswith('/context-replay/' + chunk['path']) and dt(r['result_observed_at']) < dt(first_edit['submitted_at']):
                for o in r['outputs']:
                    returned = denumber(o['text']).splitlines()
                    if returned == expected:
                        matching.append((r, o))
        if matching:
            r, o = min(matching, key=lambda x: dt(x[1]['observed_at']))
            replay.append({'chunk_id': chunk['chunk_id'], 'observed_at': o['observed_at'], 'evidence': [ev(o['ref']['path'], f"L{o['ref']['line']}; $.payload.output", '逐行对照正式片段全文一致；首次生产源码修改前已完整返回'), *refs(r, ['submitted_at'])]})
        replay_audit.append({'chunk_id': chunk['chunk_id'], 'expected_lines': len(expected), 'matched_reads': len(matching), 'first_observed_at': matching[0][1]['observed_at'] if matching else None})
    platforms = {}
    for r in records:
        for o in r['outputs']:
            for obj in json_objects(o['text']):
                if isinstance(obj, dict) and obj.get('kind') in ['compile', 'deploy', 'test', 'ab', 'cd'] and isinstance(obj.get('id'), str):
                    key = obj['id']
                    platforms.setdefault(key, []).append({'record_index': r['index'], 'observed_at': o['observed_at'], 'ref': o['ref'], 'response': obj})
    # Bind final archived source/test files to the actual runtime review manifest.
    runtime_manifests = []
    for r in records:
        for o in r['outputs']:
            for obj in json_objects(o['text']):
                if isinstance(obj, dict) and isinstance(obj.get('manifest'), list) and obj.get('snapshot_id'):
                    runtime_manifests.append((r, o, obj))
    archive = ROOT / INPUT['delivery_snapshots'][0]['path']
    match_rows = []
    for r, o, obj in runtime_manifests:
        mismatches = []
        checked = []
        for entry in obj['manifest']:
            p = archive / entry['path']
            if entry.get('type') == 'file' and p.is_file() and not entry['path'].endswith('.pyc'):
                actual = hashlib.sha256(p.read_bytes()).hexdigest()
                checked.append(entry['path'])
                if actual != entry['sha256']:
                    mismatches.append(entry['path'])
        if 'src/click/core.py' in checked:
            match_rows.append({'record_index': r['index'], 'snapshot_id': obj['snapshot_id'], 'checked_files': checked, 'mismatches': mismatches, 'ref': o['ref']})
    audit = {'record_count': len(records), 'first_production_edit': {'record_index': first_edit['index'], 'submitted_at': first_edit['submitted_at'], 'result_observed_at': first_edit['result_observed_at'], 'evidence': refs(first_edit)}, 'replay': replay_audit, 'verified_reads': replay, 'platforms': platforms, 'archive_runtime_manifest_matches': match_rows, 'conflicts': conflicts}
    (V / 'evidence-audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2))
    (V / 'audited-records.json').write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print('records', len(records), 'full replay', len(replay), '/', len(manifest['chunks']), 'first edit', first_edit['submitted_at'])
    for key, obs in platforms.items():
        actual = [x for x in obs if x['response'].get('status')]
        print('task', key, 'observations', len(obs), 'last', actual[-1]['response'].get('status'), actual[-1]['observed_at'])
    for row in match_rows:
        print('manifest', row['record_index'], 'checked', len(row['checked_files']), 'mismatches', row['mismatches'])

if __name__ == '__main__':
    build_audit()
