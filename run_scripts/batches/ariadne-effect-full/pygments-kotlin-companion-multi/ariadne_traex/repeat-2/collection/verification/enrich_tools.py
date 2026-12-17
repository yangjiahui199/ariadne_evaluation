import json
from pathlib import Path
from datetime import datetime,timezone
B=Path('../..').resolve();rows=json.load(open('tool_index.json'));by={}
for r in rows:by[(r['path'],r['call_id'])]=r
for p in sorted((B/'evidences/trae/sessions').rglob('*.jsonl')):
 for n,l in enumerate(p.open(),1):
  d=json.loads(l);q=d.get('payload',{});item=q.get('item',{})
  if q.get('type')=='item_completed' and (str(p.relative_to(B)),item.get('id')) in by:
   r=by[(str(p.relative_to(B)),item.get('id'))]
   r['actual_event_line']=n;r['actual']=q;r['actual_event_time']=d['timestamp']
json.dump(rows,open('tool_index.json','w'),ensure_ascii=False,indent=2)
print('enriched',sum('actual' in x for x in rows),'of',len(rows))
