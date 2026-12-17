import json,pathlib,subprocess,shutil
from evidence_helpers import BASE,HERE,INPUT,EXEC
scope=json.loads((BASE/'evidences/dev-flow/worktree/scope.json').read_text())['source']
expected={n['delivery_id']:n['source_snapshot'] for n in EXEC['nodes'] if n['delivery_id'] and n['source_snapshot']}
result={}
version=subprocess.run(['/usr/bin/dev_sim','--version'],capture_output=True,text=True)
for ss in INPUT['delivery_snapshots']:
    did=ss['delivery_id'];copy=HERE/'copies'/did
    cmd=['/usr/bin/dev_sim','snapshot',*scope['paths'],'--project-root',str(copy)]
    for ex in scope['exclude']+['cmp/cmpopts/zz_benchmark_probe_test.go']:cmd+=['--exclude',ex]
    cmd+=['--manifest','--json']
    p=subprocess.run(cmd,cwd=copy,capture_output=True,text=True,timeout=30)
    log=HERE/'checks'/f'{did}-source-snapshot.log';log.write_text(p.stdout+p.stderr)
    value=json.loads(p.stdout) if p.returncode==0 else None
    result[did]=dict(argv=cmd,exit_code=p.returncode,expected=expected[did],observed=value['snapshot_id'] if value else None,matches=bool(value and value['snapshot_id']==expected[did]),log=str(log.relative_to(BASE)),client_version=version.stdout.strip())
    print(did,result[did]['matches'])
    assert result[did]['matches']
(HERE/'checks/source-id-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
