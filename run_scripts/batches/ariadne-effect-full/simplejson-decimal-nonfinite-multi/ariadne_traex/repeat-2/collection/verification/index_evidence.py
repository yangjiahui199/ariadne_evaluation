import json, collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent

def rows(p):
    for i,l in enumerate(p.read_text().splitlines(),1):
        try: yield i,json.loads(l)
        except ValueError: pass

tools=[]; usages=[]; metadata=[]
for p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
    pending={}; sid=None
    for i,x in rows(p):
        d=x.get('payload',{}); typ=d.get('type'); t=x.get('timestamp')
        if x.get('type')=='session_meta':
            sid=d.get('id'); metadata.append({'session_id':sid,'path':str(p.relative_to(ROOT)), 'line':i})
        if typ in ['function_call','custom_tool_call']:
            pending[d.get('call_id')]= {'path':str(p.relative_to(ROOT)),'line':i,'started_at':t,
                 'call_id':d.get('call_id'),'name':d.get('name'), 'arguments':d.get('arguments',d.get('input')),'session_id':sid}
        if typ in ['function_call_output','custom_tool_call_output']:
            call=pending.pop(d.get('call_id'),{'path':str(p.relative_to(ROOT)), 'call_id':d.get('call_id'),'session_id':sid})
            call.update(output_line=i,finished_at=t,output=d.get('output'));tools.append(call)
        if typ=='token_count':
            usages.append({'path':str(p.relative_to(ROOT)),'line':i,'session_id':sid,'timestamp':t,'payload':d})
    tools.extend(pending.values())
(OUT/'tool-index.json').write_text(json.dumps(tools,ensure_ascii=False,indent=2))
(OUT/'usage-index.json').write_text(json.dumps(usages,ensure_ascii=False,indent=2))
(OUT/'session-index.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2))
print('sessions',len(metadata),'paired/unpaired tools',len(tools),'token records',len(usages))
for x in tools:
    args=x.get('arguments') or ''
    if any(s in str(args) for s in ['unittest discover','setup.py build_ext','unittest simplejson.tests.test_decimal','sleep ','time.sleep','dev_sim snapshot','rule-review','requirement-plans/logs','implementations/logs']):
        print(json.dumps({k:v for k,v in x.items() if k!='output'},ensure_ascii=False))
