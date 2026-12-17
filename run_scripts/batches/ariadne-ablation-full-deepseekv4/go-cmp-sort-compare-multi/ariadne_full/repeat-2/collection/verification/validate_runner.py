"""Run only the original runner's read-only validation of this collection."""
import json,sys,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
from inspect_run import BASE,V,INPUT
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import validate,instant
from jsonschema import Draft202012Validator,FormatChecker

paths=[BASE/'collection/collect-input.json',BASE/'collection/tool-events.json',BASE/'case_snapshot/evaluation/scoring.json',BASE/'case_snapshot/evaluation/collected.schema.json',BASE/'evidences/ablation.json',BASE/'evidences/commands.jsonl',BASE/'evidences/cli-invocations.jsonl']
before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
report=json.load(open(INPUT['output_file']))
schema=json.load(open(BASE/'case_snapshot/evaluation/collected.schema.json'))
criteria=json.load(open(BASE/'case_snapshot/evaluation/scoring.json'))
messages={m['message_order']:m for m in json.load(open(INPUT['messages_file']))}
event_index=json.load(open(INPUT['tool_events_file']))
checker=FormatChecker()
@checker.checks('date-time',raises=ValueError)
def utc_datetime(value):
    if isinstance(value,str):instant(value)
    return True
Draft202012Validator.check_schema(schema)
validator=Draft202012Validator(schema,format_checker=checker)
# validate does not collect, repair, query a platform or write completion flags.
validate(report,validator,INPUT['run'],messages,criteria,BASE,event_index=event_index)
after={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
assert before==after
(V/'runner-validation.log').write_text('Original runner validate: passed\nSchema, run identity, all messages and dispatch order, delivery windows and references, requirement scopes, collected facts and summaries, operational facts, Completion mode, evidence origin/boundaries/locators, raw Ariadne full trace consistency, and every local timing association checked.\nOriginal input, tool index, case criteria/schema and ablation/CLI files unchanged.\nNo collection, platform query, scoring or completion marker creation invoked.\n')
print('Original runner validate: passed')
