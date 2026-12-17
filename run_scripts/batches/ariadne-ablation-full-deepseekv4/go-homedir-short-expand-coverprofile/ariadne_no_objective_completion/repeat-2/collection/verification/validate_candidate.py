"""Run the shared read-only collector validation and inspect JSON locators."""
import json
import pathlib
import re
import sys

V=pathlib.Path(__file__).resolve().parent
B=V.parent.parent
sys.path.insert(0,'/data00/dev_sim_benchmark')
from run_scripts.collector.collect import make_validator, read_candidate
from run_scripts.collector.facts import evidence_rows

def unique_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:
            raise ValueError('duplicate JSON key: '+key)
        obj[key]=value
    return obj

def load(path):
    return json.loads(path.read_text(),object_pairs_hook=unique_object)

def field(document, expression):
    tail=expression[1:]
    tokens=re.findall(r'\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+|"[^"]+")\]',tail)
    for name,bracket in tokens:
        key=name if name else (json.loads(bracket) if bracket.startswith('"') else int(bracket))
        document=document[key]
    return document

input=load(B/'collection/collect-input.json')
schema=load(B/'case_snapshot/evaluation/collected.schema.json')
criteria=load(B/'case_snapshot/evaluation/scoring.json')
messages={m['message_order']:m for m in load(pathlib.Path(input['messages_file']))}
case=load(B/'case_snapshot/case.json')
for message in case['messages']:
    messages.setdefault(message['order'], {'message_order':message['order'],
        'sent_at':None,'received_at':None,'responded_at':None,'turn_ended_at':None})
index=load(pathlib.Path(input['tool_events_file']))
candidate=load(pathlib.Path(input['output_file']))
report=read_candidate(pathlib.Path(input['output_file']),V,make_validator(schema),
    input['run'],messages,criteria,B,event_index=index)

documents={}
lines={}
json_fields=0
references=0
for ref in evidence_rows(report):
    references+=1
    path=(B/ref['path']).resolve()
    locator=ref['locator']
    selectors=re.findall(r'\$(?:\.[A-Za-z_][A-Za-z0-9_]*|\[(?:\d+|"[^"]+")\])*',locator)
    if not selectors:
        continue
    line_match=re.search(r'\bL(\d+)',locator)
    if path.suffix=='.jsonl':
        assert line_match,(path,locator)
        if path not in lines:
            lines[path]=path.read_text().splitlines()
        document=json.loads(lines[path][int(line_match[1])-1])
    else:
        if path not in documents:
            documents[path]=load(path)
        document=documents[path]
    for expression in selectors:
        try:
            field(document,expression)
        except (IndexError,KeyError,TypeError) as error:
            raise ValueError(f'invalid JSON locator: {ref["path"]}: {expression}') from error
        json_fields+=1

assert report==candidate
output={
    'candidate':str(pathlib.Path(input['output_file'])),
    'checks':['official read_candidate with complete schema, run/message/delivery scopes, stage IDs, facts, operational fields, Completion mode, evidence origins/line ranges, original Ariadne execution, tool-event timing',
              'duplicate JSON keys and actual JSON field locators'],
    'evidence_references_checked':references,'json_field_locators_checked':json_fields,
    'messages':len(report['messages']),'deliveries':len(report['deliveries']),
    'stage_attempts':len(report['stage_attempts']),'requirement_checks':len(report['requirement_checks'])}
(V/'official-validation.log').write_text('COMMAND: /usr/bin/python3 validate_candidate.py\n'+json.dumps(output,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(output,ensure_ascii=False,indent=2))
