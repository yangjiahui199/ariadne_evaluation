import json,re
from pathlib import Path
V=Path.cwd();R=V.parents[1];C=json.load(open('candidate.json'));errors=[];checked=0;cache={}
def resolve(root,expr):
 assert expr.startswith('$');tail=expr[1:];values=[root]
 while tail:
  field=re.match(r'^\.([A-Za-z_][A-Za-z_0-9]*)',tail)
  number=re.match(r'^\[(\d+)\]',tail)
  filt=re.match(r'^\[\?\(@\.([A-Za-z_][A-Za-z_0-9]*)\s*==\s*(\d+)\)\]',tail)
  if field:
   name=field[1];tail=tail[field.end():]
   assert all(isinstance(x,dict) and name in x for x in values),(expr,name)
   values=[x[name] for x in values]
  elif number:
   n=int(number[1]);tail=tail[number.end():]
   assert all(isinstance(x,list) and n<len(x) for x in values),(expr,n)
   values=[x[n] for x in values]
  elif filt:
   name=filt[1];n=int(filt[2]);tail=tail[filt.end():]
   assert all(isinstance(x,list) for x in values),expr
   values=[row for rows in values for row in rows if isinstance(row,dict) and row.get(name)==n]
   assert values,(expr,'empty filtered selection')
  else:raise ValueError('unsupported JSON locator '+expr+' remainder '+tail)
 return values
def rows(x):
 if isinstance(x,dict):
  if {'path','locator','origin','note'}<=x.keys():yield x
  else:
   for v in x.values():yield from rows(v)
 elif isinstance(x,list):
  for v in x:yield from rows(v)
for e in rows(C):
 loc=e['locator']
 if '$' not in loc:continue
 p=R/e['path'];key=str(p)
 if key not in cache:cache[key]=p.read_text()
 txt=cache[key]
 try:
  if p.suffix=='.jsonl':
   line=re.search(r'\bL(\d+)\b',loc);assert line,(loc,'JSONL locator lacks line')
   root=json.loads(txt.splitlines()[int(line[1])-1])
  else:root=json.loads(txt)
  for part in loc.split(';'):
   if '$' in part:
    expr=part[part.index('$'):].strip();resolve(root,expr);checked+=1
 except Exception as exc:errors.append({'path':e['path'],'locator':loc,'error':str(exc)})
report={'json_field_locators_checked':checked,'files_read':len(cache),'errors':errors,'passed':not errors}
(V/'json-locator-validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False));raise SystemExit(bool(errors))
