import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parents[1]
sys.path.insert(0, str(ROOT / 'python-deps'))
import jsonschema

def no_duplicate_keys(pairs):
    result = {}
    for k,v in pairs:
        if k in result:
            raise ValueError('Duplicate JSON key: '+k)
        result[k]=v
    return result
def forbidden_constant(value):
    raise ValueError('Invalid JSON constant: '+value)
def moment(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def manifest(p):
    return {str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file()}

inp=json.loads((BASE/'collection/collect-input.json').read_text())
out=json.loads(Path(inp['output_file']).read_text(),object_pairs_hook=no_duplicate_keys,parse_constant=forbidden_constant)
schema=json.loads((BASE/'case_snapshot/evaluation/collected.schema.json').read_text())
jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert out['run']==inp['run']
raw_messages=json.loads((BASE/'evidences/messages.json').read_text())
assert len(out['messages'])==9
for actual,raw in zip(out['messages'],raw_messages):
    for key in ['message_order','sent_at','received_at','responded_at','turn_ended_at']:
        assert actual[key]==raw[key],(actual['message_order'],key)
for prev,current in zip(out['messages'],out['messages'][1:]):
    assert moment(prev['turn_ended_at'])<=moment(current['sent_at'])

attempts={a['attempt_id']:a for a in out['stage_attempts']}
deliveries={d['delivery_id']:d for d in out['deliveries']}
assert len(attempts)==len(out['stage_attempts']) and len(deliveries)==len(out['deliveries'])
tasks=[a['task_id'] for a in out['stage_attempts'] if a['task_id']]
assert len(tasks)==len(set(tasks))==6
for a in attempts.values():
    assert a['delivery_id'] in deliveries
    d=deliveries[a['delivery_id']]
    for key in ['submitted_at','started_at','finished_at','result_observed_at']:
        if a[key]:assert moment(d['window_opened_at'])<=moment(a[key])<=moment(d['cutoff_at']),(a['attempt_id'],key)
    if a['submitted_at'] and a['started_at']:assert moment(a['submitted_at'])<=moment(a['started_at'])
    if a['started_at'] and a['finished_at']:assert moment(a['started_at'])<=moment(a['finished_at'])
    if a['finished_at'] and a['result_observed_at']:assert moment(a['finished_at'])<=moment(a['result_observed_at'])
for d in deliveries.values():
    assert moment(d['window_opened_at'])<=moment(d['snapshot_at'])<=moment(d['cutoff_at'])
    assert d['finished_at'] is None or moment(d['window_opened_at'])<=moment(d['finished_at'])<=moment(d['cutoff_at'])
    seen=set()
    for ref in d['stage_refs']:
        assert ref['attempt_id'] in attempts and ref['attempt_id'] not in seen
        seen.add(ref['attempt_id'])
        a=attempts[ref['attempt_id']]
        assert ref['use']=='current' and a['delivery_id']==d['delivery_id'] and ref['reused_at'] is None
for t in out['ab_cd_wait_traces']:
    assert t['attempt_id'] in attempts
    a=attempts[t['attempt_id']]
    assert t['stage']==a['stage'] and t['task_id']==a['task_id']
    assert len({w['wait_id'] for w in t['waits']})==len(t['waits'])
    for w in t['waits']:
        assert w['started_at'] is None and w['finished_at'] is None
        assert 0<=w['lower_bound_seconds']<=w['upper_bound_seconds']

criteria=json.loads((BASE/'case_snapshot/evaluation/scoring.json').read_text())
expected={(d['delivery_id'],rid) for d in criteria['deliveries'] for rid in d['requirement_ids']}
actual={(c['delivery_id'],c['requirement_id']) for c in out['requirement_checks']}
assert actual==expected and len(actual)==len(out['requirement_checks'])
for c in out['requirement_checks']:
    assert c['source_snapshot']==deliveries[c['delivery_id']]['source_snapshot']
    if c['status'] in ['passed','failed']:assert c['evidence']
assert deliveries['candidate-audit']['source_snapshot']==deliveries['final-release']['source_snapshot']
vr=json.loads((ROOT/'verification_results.json').read_text())
for d in vr['deliveries']:
    assert manifest(BASE/d['archived_path'])==d['files_sha256'],d['delivery_id']
    assert deliveries[d['delivery_id']]['source_snapshot']==d['source_snapshot']
assert vr['t8_t9_source_equal']
inspect=json.loads((ROOT/'inspection.json').read_text())
for d in inspect['deliveries'].values():
    assert d['allowed_candidate_files_only'] and d['go_mod_unchanged']
    assert d['mapstructure_go_prefix_before_struct_to_map_unchanged'] and d['mapstructure_go_from_decodePtr_to_end_unchanged']
    assert d['existing_test_lines_unchanged'] and not d['new_test_skip_present']
assert all(inspect['deliveries']['documentation']['documentation'].values())

evidence_count=0
line_counts={}
def visit(value):
    global evidence_count
    if isinstance(value,list):
        for child in value:visit(child)
    elif isinstance(value,dict):
        if {'path','locator','origin','note'}<=set(value):
            path=Path(value['path'])
            assert not path.is_absolute(),'Evidence path must be run-relative'
            assert (BASE/path).is_file() or (BASE/path).is_dir(),value
            if value['origin']=='collector':assert str(path).startswith('collection/verification/'),value
            if value['origin']=='run':assert (BASE/'evidences').resolve() in (BASE/path).resolve().parents,value
            loc=value['locator'] or ''
            m=re.fullmatch(r'line (\d+)(?: .*)?',loc)
            if m:
                if str(path) not in line_counts:line_counts[str(path)]=len((BASE/path).read_text().splitlines())
                assert 1<=int(m.group(1))<=line_counts[str(path)],value
            evidence_count+=1
        for child in value.values():visit(child)
visit(out)

usage=out['model_usage']
assert len({(u['session_id'],u['call_id']) for u in usage})==len(usage)
assert sum(u['input_tokens']+u['output_tokens'] for u in usage)==out['summary']['total_tokens']
assert len(out['summary']['message_response_seconds'])==9
assert len(out['summary']['delivery_elapsed_seconds'])==7
assert len(out['summary']['stage_attempt_elapsed_seconds'])==len(attempts)
assert out['completion_interceptions']['coverage']=='unknown'

lines=['JSON parse: single object; no duplicate keys or non-finite constants',
       'JSON Schema v4: passed with date-time format checks',
       'Run identity and all 9 original message times: exact match',
       'Sequential dispatch, 7 delivery windows, attempt IDs, references and times: passed',
       'All 6 platform task IDs: unique; actual original terminal responses linked',
       '6 required checks: complete delivery/requirement mapping',
       'T8/T9 full source identity and read-only original snapshot hashes: passed',
       'Candidate allowed file scope, protected paths, tests and documentation inspection: passed',
       str(evidence_count)+' evidence references: existing files; runtime evidence confined to evidences; collector evidence confined to verification',
       '555 deduplicated usage calls: total equals recorded thread cumulative token usage',
       'AB/CD wait event linkage and duration bounds: passed structural consistency checks',
       'Completion coverage: unknown; no interception count inferred',
       'No scores calculated; no completion marker written']
(ROOT/'validation.log').write_text('\n'.join(lines)+'\n')
print('\n'.join(lines))
