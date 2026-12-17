import json, re, shlex
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
INPUT = json.loads((V.parent/'collect-input.json').read_text())
R = Path(INPUT['run_dir'])
INDEX = json.loads(Path(INPUT['tool_events_file']).read_text())['records']
EXEC = json.loads(Path(INPUT['ariadne_execution_file']).read_text())
MESSAGES = json.loads(Path(INPUT['messages_file']).read_text())
CACHE = {}
def lines(path):
    p = R/path
    if str(p) not in CACHE:
        CACHE[str(p)] = [json.loads(l) for l in p.read_text().splitlines()]
    return CACHE[str(p)]
def raw(r, field):
    return [lines(e['path'])[e['line']-1] for e in r['evidence'].get(field, [])]
def args(r):
    a = raw(r,'submitted_at')[0]['payload']['arguments']
    return json.loads(a) if isinstance(a,str) else a
def output(r):
    return '\n'.join(str(e.get('payload',{}).get('output','')) for e in raw(r,'result_observed_at'))
def ev(path, locator, note, origin='run'):
    if '/' in locator and '$' in locator:
        head,*rest=locator.split('/')
        field=head[head.rfind('$'):]
        prefix='$.' if '[?(' in field else field[:field.rfind('.')+1]
        locator='; '.join([head]+[prefix+p for p in rest])
    return dict(path=str(path),locator=locator,origin=origin,note=note)
def refs(r):
    out=[]; seen=set()
    for k,entries in r['evidence'].items():
        for e in entries:
            key=(e['path'],e['line'])
            if key not in seen:
                out.append(ev(e['path'],f"L{e['line']}",f"{r['call_id']}: {k}; actual raw tool event"));seen.add(key)
    return out
def dt(s):
    if s is None:return None
    return datetime.fromisoformat(re.sub(r'(\.\d{6})\d+(?=Z)',r'\1',s).replace('Z','+00:00'))
def sec(a,b):
    return round((dt(b)-dt(a)).total_seconds(),6) if a and b and dt(b)>=dt(a) else None
def iso_ms(n):
    return datetime.fromtimestamp(n/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def msg_for(t):
    return next((m['message_order'] for m in reversed(MESSAGES) if t and dt(t)>=dt(m['received_at'])),None)
def sid_node(sid):
    return next((n for n in EXEC['nodes'] if any(a['session_id']==sid for a in n['attempts'])),None)
def test_command_scope(r):
    # Inspect the archived shell command without executing it. Test preflight,
    # result filtering, and report capture may form one direct test-stage action.
    # A distinct review/build action or a multi-test script is a command container.
    cmd=args(r).get('command','')
    assert cmd==r['command']
    lexer=shlex.shlex(cmd.replace('\\\n',' '),posix=True,punctuation_chars=';&|<>')
    lexer.whitespace_split=True;lexer.commenters='#'
    tokens=list(lexer);groups=[[]];background=False
    for token in tokens:
        if token in ('&&',';','|','||','&'):
            background=background or token=='&';groups.append([])
        else:groups[-1].append(token)
    commands=[g for g in groups if g]
    tests=[g for g in commands if len(g)>1 and g[:2]==['go','test']]
    support_names={'cd','echo','gofmt','cat','head','tail','grep','sed','sort','uniq','wc','ls','cp','mkdir','printf'}
    def support(g):
        return g[0] in support_names or g[:2] in (['go','version'],['go','vet']) or bool(re.match(r'^[A-Za-z_][A-Za-z_0-9]*=',g[0]))
    other=[g[:2] for g in commands if g[:2]!=['go','test'] and not support(g)]
    reasons=[]
    if len(tests)!=1:reasons.append(f'{len(tests)} executable go test segments')
    if other:reasons.append('separate business/script actions: '+', '.join(' '.join(g) for g in other))
    if background:reasons.append('background execution')
    # Navigation can flag a script container even when its visible commands are
    # test wrappers. With no child CommandExecution record, retain only its whole
    # command interval; never treat the navigation hint as a business verdict.
    if r['scope_hint']=='command_container':reasons.append('archived script container has no separate internal test timing')
    scope='command_container' if reasons else 'stage_command'
    return scope, {'reason':'; '.join(reasons) if reasons else 'one directly observed test-stage command, including its test preflight and result/report handling; no separate build or review business action',
                   'executable_commands':[g[:2] for g in commands],
                   'test_support_commands':[g[:2] for g in commands if support(g)],
                   'separate_internal_test_execution_event':False}
def dump(path,d):
    (V/path).write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
