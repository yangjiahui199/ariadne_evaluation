import datetime as dt
import json
import pathlib
import sys

V=pathlib.Path(__file__).resolve().parent
I=json.loads((V.parent/'collect-input.json').read_text())
R=pathlib.Path(I['run_dir'])
sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.facts import calculated_summary

path=pathlib.Path(I['output_file'])
d=json.loads(path.read_text())
aid='local-call_oivme0q5jhwujpor1f5rdda1'
x=next(a for a in d['stage_attempts'] if a['attempt_id']==aid)
t=next(r for r in json.loads(pathlib.Path(I['tool_events_file']).read_text())['records']
       if all(r[k]==x['parameters']['tool_event_ref'][k] for k in ('session_id','turn_id','call_id')))
source=t['evidence']['submitted_at'][0]['path']
lines=(R/source).read_text().splitlines()
call=json.loads(lines[57])
completed=json.loads(lines[60])
response=json.loads(lines[61])
assert call['payload']['type']=='function_call' and call['payload']['call_id']==t['call_id']
assert completed['payload']['item']['type']=='CommandExecution'
assert completed['payload']['item']['id']==t['call_id']
assert response['payload']['type']=='function_call_output' and response['payload']['call_id']==t['call_id']
assert all(z['payload'].get('turn_id',z['payload'].get('internal_chat_message_metadata_passthrough',{}).get('turn_id'))==t['turn_id']
           for z in (call,completed,response))
def iso(ms):
    return dt.datetime.fromtimestamp(ms/1000,dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
interval=dict(submitted_at=call['timestamp'],started_at=iso(completed['payload']['started_at_ms']),
              finished_at=iso(completed['payload']['completed_at_ms']),result_observed_at=response['timestamp'])
assert 'git status --short' in x['parameters']['command'] and 'git diff -- babel/messages/catalog.py' in x['parameters']['command']
original={k:x[k] for k in ('status','submitted_at','started_at','finished_at','result_observed_at')}
x['parameters']['tool_event_ref']['scope']='command_container'
x['parameters']['command_interval']=interval
x['parameters']['command_interval_note']='命令同时执行 git status 和 git diff；原始 CommandExecution 仅证明整条命令区间，无法给出内部范围检查的精确阶段起止。'
x['submitted_at']=interval['submitted_at']
x['started_at']=None
x['finished_at']=None
x['result_observed_at']=interval['result_observed_at']
note='精确阶段起止未知；整条命令区间保存在 parameters.command_interval，业务通过判定仍依据原始输出。'
if note not in x['reason']:x['reason']+=' '+note
lim=f'{aid} 的原始 {source}:L58/L61/L62 只提供包含 git status 和 git diff 的整条命令区间；parameters.tool_event_ref.scope=command_container，阶段 started_at/finished_at=null，对应阶段耗时=null，提交与结果观察时点及业务结果保持原始证据。'
if lim not in d['limitations']:d['limitations'].append(lim)
d['summary'].update(calculated_summary(d))
path.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps(dict(attempt_id=aid,original=original,command_interval=interval,
                     corrected={k:x[k] for k in ('status','submitted_at','started_at','finished_at','result_observed_at')},
                     summary_recalculated=True),ensure_ascii=False,indent=2))
