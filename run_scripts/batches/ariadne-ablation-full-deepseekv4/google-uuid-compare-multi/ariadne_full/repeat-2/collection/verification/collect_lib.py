import json,pathlib,re,datetime,functools
B=pathlib.Path(__file__).resolve().parents[2]; V=pathlib.Path(__file__).resolve().parent
I=json.load(open(B/'collection/collect-input.json')); E=json.load(open(I['ariadne_execution_file'])); R=json.load(open(I['tool_events_file']))['records']; M=json.load(open(I['messages_file']))
def ev(path,locator,note,origin='run'):return {'path':str(path),'locator':locator,'origin':origin,'note':note}
@functools.lru_cache(None)
def lines(path):return (B/path).read_text().splitlines()
def raw(path,n):return json.loads(lines(path)[n-1])
def output(r):return '\n'.join(str(raw(o['path'],o['line'])['payload'].get('output','')) for o in r['observations'])
def args(r):
 x=r['evidence']['submitted_at'][0];return json.loads(raw(x['path'],x['line'])['payload'].get('arguments','{}'))
def evidence(r,note='实际调用、命令执行区间及执行方收到的原始输出'):
 refs=[]
 for rs in r['evidence'].values():
  for x in rs:
   if (x['path'],x['line']) not in refs:refs.append((x['path'],x['line']))
 return [ev(p,f'L{n}',note) for p,n in refs]
def json_objects(s):
 dec=json.JSONDecoder();out=[];pos=0
 while pos<len(s):
  m=re.search(r'[\{\[]',s[pos:])
  if not m:break
  at=pos+m.start()
  try:j,n=dec.raw_decode(s[at:]);out.append(j);pos=at+n
  except ValueError:pos=at+1
 return out
def dt(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def iso_ms(ms):return datetime.datetime.fromtimestamp(ms/1000,datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def delta(s,e):return round((dt(e)-dt(s)).total_seconds(),6) if s and e and dt(e)>=dt(s) else None
# Enrich FileChange timings omitted by navigation index, from original matching events.
for r in R:
 if r['name'] not in ['Write','Edit']:continue
 x=r['evidence']['submitted_at'][0]
 for n,l in enumerate(lines(x['path']),1):
  j=json.loads(l);p=j.get('payload',{});item=p.get('item',{})
  if j.get('type')=='event_msg' and p.get('type')=='item_completed' and item.get('id')==r['call_id']:
   for k,msk in [('started_at','started_at_ms'),('finished_at','completed_at_ms')]:
    ms=p.get(msk,item.get(msk))
    if isinstance(ms,(int,float)):r[k]=iso_ms(ms);r['evidence'][k]=[{'path':x['path'],'line':n}]
def mo(time):
 for m in M:
  if m['received_at'] and dt(m['received_at'])<=dt(time) and dt(time)<=dt(m['turn_ended_at'] or I['run']['ended_at']):return m['message_order']
 return None
