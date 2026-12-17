import json, hashlib, shutil, subprocess, os, difflib
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
R = V.parent.parent
I = json.loads((V.parent/'collect-input.json').read_text())
S = R / I['delivery_snapshots'][0]['path']
C = V / 'candidate-workspace'
shutil.copytree(S, C, dirs_exist_ok=True)
src = json.loads((R/'evidences/dev-flow/implementations/source.json').read_text())
manifest = src['raw']['review']['response']['manifest']
hashes = [{'path':x['path'], 'expected':x['sha256'], 'actual':hashlib.sha256((S/x['path']).read_bytes()).hexdigest()} for x in manifest]
assert all(x['actual']==x['expected'] for x in hashes)
assert {str(p.relative_to(S)) for p in S.rglob('*') if p.is_file()} == {x['path'] for x in manifest}
base = R/'case_snapshot/setups/gjson'
changes = {}
for p in base.rglob('*'):
    if p.is_file():
        rel = str(p.relative_to(base))
        if (S/rel).read_bytes()!=p.read_bytes():
            changes[rel] = ''.join(difflib.unified_diff(p.read_text().splitlines(True),(S/rel).read_text().splitlines(True),fromfile=rel,tofile=rel))
tests_preserved = (S/'gjson_test.go').read_bytes().startswith((base/'gjson_test.go').read_bytes())
gomod_only = (S/'go.mod').read_text() == (base/'go.mod').read_text().replace('go 1.12','go 1.23')
fixture_preserved = (S/'ci-fixtures/go-cache').read_bytes() == (R/'case_snapshot/setups/ci-fixtures/go-cache').read_bytes()
report = {'source_snapshot':src['source_snapshot'],'test_snapshot':src['test_snapshot'],'review_snapshot':src['review_snapshot'], 'delivery_archive':I['delivery_snapshots'][0], 'manifest_matches':hashes,'changed_files':list(changes),'existing_tests_preserved':tests_preserved,'gomod_only_go_directive':gomod_only,'fixture_preserved':fixture_preserved,'scope_passed':set(changes)=={'gjson.go','gjson_test.go','README.md','go.mod'} and tests_preserved and gomod_only and fixture_preserved}
(V/'scope-diff.patch').write_text('\n'.join(changes.values()))
(V/'snapshot-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
shutil.copyfile(R/'case_snapshot/evaluation/verify_test.go.txt',C/'zz_benchmark_probe_test.go')
env = os.environ.copy()
env.update(GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'))
commands = [['go','version'],['go','test','-count=1','-v','-run','^TestBenchmark','.']]
results = []
for idx,cmd in enumerate(commands):
    start = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    p = subprocess.run(cmd,cwd=C,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    end = datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
    log = V/('toolchain.log' if idx==0 else 'probe.log')
    log.write_text(p.stdout)
    results.append({'argv':cmd,'cwd':str(C.relative_to(R)),'started_at':start,'finished_at':end,'exit_code':p.returncode,'output':str(log.relative_to(R)),'environment':{'GOCACHE':env['GOCACHE'],'GOMODCACHE':env['GOMODCACHE']}})
    print(' '.join(cmd),p.returncode,p.stdout,flush=True)
(V/'verification-commands.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
