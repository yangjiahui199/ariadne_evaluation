import sys,json,pathlib,hashlib
import jsonschema
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate
from run_scripts.collector.facts import validate_evidence,validate_facts
from run_scripts.collector.tool_events import validate_attempt_timing
V=pathlib.Path.cwd();B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text());C=json.loads(pathlib.Path(I['output_file']).read_text());S=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text());SCHEMA=json.loads((B/'case_snapshot/evaluation/collected.schema.json').read_text());IDX=json.loads(pathlib.Path(I['tool_events_file']).read_text());MESSAGES={m['message_order']:m for m in json.loads(pathlib.Path(I['messages_file']).read_text())}
validator=jsonschema.Draft202012Validator(SCHEMA,format_checker=jsonschema.FormatChecker())
validate(C,validator,I['run'],MESSAGES,S,B,event_index=IDX)
report={'run_id':C['run']['run_id'],'shared_collector_validate':'passed','schema':'passed','evidence_sources_and_locations':'passed','fact_and_summary_validation':'passed','completion_ablation':'passed','original_ariadne_execution_consistency':'passed','original_tool_timing_and_scope':'passed','candidate_sha256':hashlib.sha256(pathlib.Path(I['output_file']).read_bytes()).hexdigest(),'stage_attempts':len(C['stage_attempts']),'validator_source':'/data00/dev_sim_benchmark/run_scripts/collector/collect.py:validate','note':'只调用共享校验函数读取本次归档；未调用运行器主入口、未重建索引或外部执行文件、未创建平台任务或完成标志。'}
(V/'repair-3-shared-validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');print(json.dumps(report,ensure_ascii=False,indent=2))
