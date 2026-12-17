import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess

V = Path(__file__).resolve().parent
B = V.parents[1]
env = dict(os.environ, TMPDIR=str(V / 'tmp'), GOCACHE=str(V / 'go-cache'))
env.pop('JP_UNQUOTED', None)
baseline = V / 'baseline-copy'
shutil.copytree(B / 'case_snapshot/setups/jp', baseline)
result = []
log = V / 'supplement.log'

def event(kind, **fields):
    item = dict(kind=kind, origin='collector', **fields)
    result.append(item)
    with log.open('a') as f:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')
    print(kind, fields.get('round'), fields.get('name'), fields.get('returncode'), flush=True)

def run(command, cwd, name, n=None, data=None):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    p = subprocess.run(command, cwd=cwd, env=env, input=data, capture_output=True, timeout=120)
    finished = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
    event('command', name=name, round=n, command=[str(x) for x in command], cwd=str(cwd), input_bytes=len(data) if data is not None else None, stdout=p.stdout.decode(errors='replace'), stderr=p.stderr.decode(errors='replace'), returncode=p.returncode, started_at=started, finished_at=finished)
    return p

for n in [0,2,3,4,5,6,7,8]:
    cwd = baseline if n == 0 else V / ('round-%02d' % n)
    binary = cwd / 'collector-jp'
    run(['go','build','-o',str(binary),'.'],cwd,'build',n)
    expr = cwd / 'collector-expression.txt'
    expr.write_text('a\n')
    p = run([binary,'-e',expr,'b'],cwd,'legacy_file_precedence',n,b'{"a":1,"b":2}')
    event('assertion', round=n, name='legacy_file_precedence', expected_returncode=0, expected_stdout='1\n', passed=p.returncode == 0 and p.stdout == b'1\n')
    if n >= 4:
        for size, expected in [(1048576,0),(1048577,2)]:
            p = run([binary,'--jsonl','length(@)'],cwd,'declared_default_limit_'+str(size),n,b'"'+b'x'*(size-2)+b'"\n')
            event('assertion',round=n,name='declared_default_limit_'+str(size),expected_returncode=expected,passed=p.returncode==expected)
        for ending, expected in [(b'\n',0),(b'\r\n',0),(b'\r',2)]:
            p=run([binary,'--jsonl','--max-record-bytes=1','@'],cwd,'one_byte_limit_ending_'+repr(ending),n,b'1'+ending)
            event('assertion',round=n,name='one_byte_limit_ending_'+repr(ending),expected_returncode=expected,passed=p.returncode==expected)
    if n == 5:
        run(['go','test','-count=1','-run','TestJPSubprocess','-v','-timeout','30s','./...'],cwd,'actual_subprocess_regressions',n)
(V / 'supplement-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
