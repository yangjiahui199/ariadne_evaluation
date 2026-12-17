import json,hashlib,re
from pathlib import Path
V=Path.cwd();R=V.parents[1];I=json.load(open(V.parent/'collect-input.json'));rows=[]
for n,s in enumerate(I['delivery_snapshots'],2):
 a=R/s['path'];k=n-1;meta=R/f'evidences/dev-flow/ci-tests/rule-review/attempts/{k:04}/meta.json';d=json.load(open(meta))
 pm=meta.parent/'review_snapshot.json';m={e['path']:e.get('sha256') for e in json.load(open(pm)).get('manifest',[])} if pm.exists() else d.get('source_snapshot_sha256',{})
 hashes={str(p.relative_to(a)):hashlib.sha256(p.read_bytes()).hexdigest() for p in a.rglob('*') if p.is_file()}
 checks={f:hashes.get(f)==m[f] for f in ['jp.go','jp_test.go','README.md','go.mod','go.sum'] if f in m}
 previous=R/I['delivery_snapshots'][n-3]['path'] if n>2 else None
 delta=[]
 if previous:
  ph={str(p.relative_to(previous)):hashlib.sha256(p.read_bytes()).hexdigest() for p in previous.rglob('*') if p.is_file()}
  delta=[f for f in sorted(hashes.keys()|ph.keys()) if hashes.get(f)!=ph.get(f)]
 row={'round':n,'archive':s['path'],'archive_snapshot_at':s['snapshot_at'],'recorded_source_snapshot':d.get('source_snapshot'),'per_file_sha256':hashes,'matching_review_checks':checks,'review_evidence':str((pm if pm.exists() else meta).relative_to(R)),'changed_from_previous_delivery':delta}
 rows.append(row)
print([(r['round'],r['matching_review_checks'],r['changed_from_previous_delivery']) for r in rows])
# verify text once compilation and bounded discard using actual archived source.
rows[0]['compile_once']={'file':'jp.go','compile_lines':[j for j,l in enumerate((R/I['delivery_snapshots'][0]['path']/'jp.go').read_text().splitlines(),1) if 'jmespath.Compile(' in l]}
Path('snapshot-audit.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
