import json,re,datetime,sys
from pathlib import Path
sys.path.insert(0,str(Path('validation-deps').resolve()))
from jsonschema import Draft202012Validator,FormatChecker
R=Path('../..').resolve();I=json.loads(Path('../collect-input.json').read_text());P=Path(I['output_file']);C=json.loads(P.read_text());schema=json.loads((Path(I['case_root'])/'evaluation/collected.schema.json').read_text());Draft202012Validator.check_schema(schema);Draft202012Validator(schema,format_checker=FormatChecker()).validate(C)
def refs(x):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=x.keys():yield x
  for v in x.values():yield from refs(v)
 elif isinstance(x,list):
  for v in x:yield from refs(v)
def resolve(data,path):
 vals=[data]
 for m in re.finditer(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+|\*)\]',path[1:]):
  key,n=m.groups();new=[]
  for v in vals:
   if key:
    assert isinstance(v,dict) and key in v,(path,key)
    new.append(v[key])
   elif n=='*':
    assert isinstance(v,list),(path,n)
    new.extend(v)
   else:
    assert isinstance(v,list) and int(n)<len(v),(path,n)
    new.append(v[int(n)])
  vals=new
 return vals
count=0
for e in refs(C):
 path=Path(e['path']);path=(path if path.is_absolute() else R/path).resolve();assert path.is_file(),str(path);loc=e['locator'];assert loc
 assert path.is_relative_to(R),str(path)
 if e['origin']=='collector':assert path.is_relative_to(Path(I['verification_dir']).resolve()) and path!=P.resolve(),str(path)
 else:assert not path.is_relative_to(R/'collection') and not path.is_relative_to(R/'.runtime'),str(path)
 for token in loc.split(';'):
  token=token.strip()
  if token.startswith('L'):
   match=re.fullmatch(r'L(\d+)(?:-L?(\d+))?',token);assert match,(path,loc)
   start=int(match[1]);end=int(match[2] or start);assert 1<=start<=end<=len(path.read_text().splitlines()),(path,loc)
  elif token.startswith('$'):
   if path.suffix=='.jsonl':
    line_match=re.search(r'L(\d+)',loc);assert line_match,(path,loc)
    resolve(json.loads(path.read_text().splitlines()[int(line_match[1])-1]),token)
   else:resolve(json.loads(path.read_text()),token)
  else:raise AssertionError((path,loc))
 assert e['path']!='collection/tool-events.json'
 count+=1
assert C['run']==I['run']
case=json.loads((Path(I['case_root'])/'case.json').read_text());assert [m['message_order'] for m in C['messages']]==[m['order'] for m in case['messages']]
s=json.loads((Path(I['case_root'])/'evaluation/scoring.json').read_text());assert {d['delivery_id'] for d in C['deliveries']}=={d['delivery_id'] for d in s['deliveries']}
assert {(r['delivery_id'],r['requirement_id']) for r in C['requirement_checks']}=={(d['delivery_id'],rid) for d in s['deliveries'] for rid in d['requirement_ids']}
aids=[a['attempt_id'] for a in C['stage_attempts']];assert len(aids)==len(set(aids))
tids=[a['task_id'] for a in C['stage_attempts'] if a['task_id']];assert len(tids)==len(set(tids))
for d in C['deliveries']:
 assert set(r['attempt_id'] for r in d['stage_refs'])<=set(aids)
 assert d['window_opened_at'] and d['cutoff_at']
 assert any(e['path']=='collection/verification/ariadne-execution.json' and e['origin']=='collector' for e in d['evidence'])
 for a in C['stage_attempts']:
  for key in ['submitted_at','started_at','finished_at','result_observed_at']:
   if a[key]:assert d['window_opened_at']<=a[key]<=d['cutoff_at'],(a['attempt_id'],key,a[key])
  if a['started_at'] and a['finished_at']:assert a['started_at']<=a['finished_at']
  if a['finished_at'] and a['result_observed_at']:assert a['finished_at']<=a['result_observed_at']
for w in C['ab_cd_wait_traces']:
 assert w['attempt_id'] in aids and w['task_id'] in tids
 for e in w['waits']:
  if e['lower_bound_seconds'] is not None and e['upper_bound_seconds'] is not None:assert e['lower_bound_seconds']<=e['upper_bound_seconds']
assert len(C['summary']['message_response_seconds'])==len(C['messages'])
assert len(C['summary']['delivery_elapsed_seconds'])==len(C['deliveries'])
assert len(C['summary']['stage_attempt_elapsed_seconds'])==len(C['stage_attempts'])
assert C['summary']['total_tokens']==sum(u['input_tokens']+u['output_tokens'] for u in C['model_usage'])
assert len({(u['session_id'],u['call_id']) for u in C['model_usage']})==len(C['model_usage'])
print('Schema, evidence locators, declared records, ID references, runtime windows, wait bounds and summary checks passed.')
print('Evidence references:',count)
