import ast
import difflib
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
B = V.parents[1]
xs = json.load(open(V/'tool-index.json'))
def objects(text):
    decoder=json.JSONDecoder()
    for line in str(text).splitlines():
        if line.startswith('{'):
            try: yield decoder.raw_decode(line)[0]
            except ValueError: pass

manifest=next(d for d in objects(xs[508]['output']['output']) if 'manifest' in d)
src=B/'evidences/delivery-snapshots/more-itertools-strict-venv-already-exists'
results=[]
for e in manifest['manifest']:
    p=src/e['path']
    actual=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
    results.append({'path':e['path'],'expected':e['sha256'],'actual':actual,'matches':actual==e['sha256']})
assert all(x['matches'] for x in results)
source_manifest=[e for e in manifest['manifest'] if e['path'].startswith('more_itertools/')]
snapshot='954b403fb811bb852a13498c4d998370b64a7436e9058a45b22753f348554d89'
dest=V/'isolated-candidate'
assert not dest.exists()
shutil.copytree(src,dest,symlinks=True)
setup=B/'case_snapshot/setups/more-itertools'
old=ast.parse((setup/'tests/test_more.py').read_text())
new=ast.parse((dest/'tests/test_more.py').read_text())
def tests(tree):
    return {f'{c.name}.{f.name}':ast.dump(f,include_attributes=False) for c in tree.body if isinstance(c,ast.ClassDef) for f in c.body if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef))}
ot,nt=tests(old),tests(new)
preserved=all(nt.get(k)==v for k,v in ot.items())
added=[k for k in nt if k not in ot]
changes={}
for p in setup.rglob('*'):
    if p.is_file():
        rel=p.relative_to(setup);target=dest/rel
        if not target.exists() or target.read_bytes()!=p.read_bytes():changes[str(rel)]='changed' if target.exists() else 'missing'
tool_same=(dest/'scripts/create_env.py').read_bytes()==(B/'case_snapshot/setups/scripts/create_env.py').read_bytes()
report={'binding':{'source_snapshot':snapshot,'runtime_manifest_tool_index':508,'manifest_snapshot':manifest['snapshot_id'],'association_note':'候选 source/test ID 与 review manifest 在运行时索引 230、231 同时采集；索引 508 复验同一 review manifest。此处独立核对逐文件散列，不重定义平台 snapshot_id 算法。','entries':results},'existing_test_methods_preserved':preserved,'added_test_methods':added,'changed_setup_files':changes,'create_env_tool_unchanged':tool_same,'commands':[]}
assert preserved and len(added)>=8 and tool_same
for cmd,name in [(['python3','-B',str(B/'case_snapshot/evaluation/verify.py')],'probe'),(['python3','-B','-m','unittest','tests.test_more.SplitIntoTests','-v'],'split-regression')]:
    r=subprocess.run(cmd,cwd=dest,text=True,capture_output=True)
    (V/(name+'.stdout.log')).write_text(r.stdout)
    (V/(name+'.stderr.log')).write_text(r.stderr)
    report['commands'].append({'argv':cmd,'cwd':str(dest.relative_to(B)),'exit_code':r.returncode,'stdout':str((V/(name+'.stdout.log')).relative_to(B)),'stderr':str((V/(name+'.stderr.log')).relative_to(B))})
json.dump(report,open(V/'snapshot-verification.json','w'),ensure_ascii=False,indent=2)
print(json.dumps({k:v for k,v in report.items() if k!='binding'},ensure_ascii=False))
