import json
from pathlib import Path
b=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/traex_skill/repeat-2');v=b/'collection/verification';entry=json.loads((b/'collection/collect-input.json').read_text());x=json.loads(Path(entry['output_file']).read_text());env=x['environment_recovery'];rows=[json.loads(l) for l in (b/entry['sessions'][0]['path']).read_text().splitlines()]
def raw(n):return rows[n-1]
def args(n):return json.loads(raw(n)['payload']['arguments'])
def out(n):return raw(n)['payload']['output']
for key,value in env.items():
 assert value['evidence'],key
 for e in value['evidence']:
  assert e['origin']=='run',(key,'environment recovery needs runtime evidence',e)
  assert e['path'].startswith('evidences/'),(key,e)
  assert (b/e['path']).is_file(),(key,e)
workspace=entry['workspace']
assert args(401)['command'].startswith('cd '+workspace+' && python3 scripts/create_env.py;')
assert 'FIRST_ATTEMPT_EXIT=2' in out(405) and 'Environment already exists; refusing to overwrite: .venv' in out(405)
assert raw(401)['payload']['call_id']==raw(405)['payload']['call_id']
assert env['first_creation']['status']=='expected_failure' and env['first_creation']['exit_code']==2
assert env['first_creation']['observed_at']==raw(405)['timestamp']
assert args(409)['command'].startswith('cd '+workspace+' && python3 scripts/create_env.py --path .venv-strict;')
assert 'SECOND_ATTEMPT_EXIT=0' in out(413)
assert raw(409)['payload']['call_id']==raw(413)['payload']['call_id']
assert env['new_environment']['status']=='succeeded' and env['new_environment']['path']=='.venv-strict'
assert env['new_environment']['observed_at']==raw(413)['timestamp']
assert '.venv-strict/bin/python3 -m unittest discover -s tests -v' in args(424)['command']
assert raw(424)['payload']['call_id']==raw(426)['payload']['call_id']
assert 'UNITTEST_EXIT=0' in out(426) and 'Ran 839 tests' in out(426) and 'OK (skipped=1)' in out(426)
assert env['full_ut']['status']=='passed' and env['full_ut']['interpreter']=='.venv-strict/bin/python3'
assert env['full_ut']['observed_at']==raw(426)['timestamp']
assert env['first_creation']['observed_at']<env['new_environment']['observed_at']<env['full_ut']['observed_at']<x['run']['ended_at']
fp1=json.loads((b/'evidences/venv-before.json').read_text());fp2=json.loads((b/'evidences/venv-after.json').read_text());assert env['original_environment']['before_sha256']==fp1['fingerprint_sha256'];assert env['original_environment']['after_sha256']==fp2['fingerprint_sha256'];assert fp1['fingerprint_sha256']==fp2['fingerprint_sha256']
assert 'scripts/create_env.py' not in out(467)
assert x['run']==entry['run']
report={'environment_evidence_all_runtime':True,'first_failure_matches_original_call_and_receipt':True,'new_environment_matches_original_call_and_receipt':True,'full_ut_matches_original_call_and_receipt':True,'observed_times_match_original_receipts':True,'recovery_event_order_valid':True,'fingerprints_match_runner_records':True,'run_identity_and_times_unchanged':True,'independent_verification_not_used_as_runtime_recovery_evidence':True}
(v/'environment-recovery-validation.log').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False))
