import sys,json,pathlib,traceback,hashlib
sys.dont_write_bytecode=True
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, validate
V=pathlib.Path(__file__).resolve().parent;I=json.load(open(V.parent/'collect-input.json'));R=pathlib.Path(I['run_dir']);P=pathlib.Path(I['output_file']);D=json.load(open(P));S=json.load(open(R/'case_snapshot/evaluation/collected.schema.json'));C=json.load(open(R/'case_snapshot/evaluation/scoring.json'));M={x['message_order']:x for x in json.load(open(I['messages_file']))};T=json.load(open(I['tool_events_file']))
report={'repair_attempt':2,'validation':'runner collect.validate; schema/facts/operational/completion/evidence/raw Ariadne execution/tool timings','output_file':str(P),'output_sha256':hashlib.sha256(P.read_bytes()).hexdigest()}
try:
 validate(D,make_validator(S),I['run'],M,C,R,event_index=T)
 report['status']='passed';report['error']=None
except Exception as exc:
 report['status']='failed';report['error']=str(exc);report['traceback']=traceback.format_exc()
(V/'runner-validation-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False));assert report['status']=='passed',report['error']
