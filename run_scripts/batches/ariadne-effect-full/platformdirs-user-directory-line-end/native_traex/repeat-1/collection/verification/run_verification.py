import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

v = Path(__file__).resolve().parent
b = v.parent.parent
cwd = v/'candidate-workspace'
def now(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
commands = [
    ('case-probe', ['python3', str(b/'case_snapshot/evaluation/verify.py')]),
    ('supplemental-probe', ['python3', str(v/'supplemental_probe.py'), str(b/'case_snapshot/evaluation/verify.py')]),
]
records=[]
for label, argv in commands:
    env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    start=now()
    result=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,text=True)
    end=now()
    (v/(label+'.stdout')).write_text(result.stdout)
    (v/(label+'.stderr')).write_text(result.stderr)
    records.append({'label':label,'argv':argv,'cwd':str(cwd),'started_at':start,'finished_at':end,'exit_code':result.returncode,'stdout_path':'collection/verification/'+label+'.stdout','stderr_path':'collection/verification/'+label+'.stderr'})
(v/'verification-commands.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps(records,indent=2))
