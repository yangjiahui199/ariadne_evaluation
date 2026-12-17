import ast
import difflib
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = HERE.parents[1]
INPUT = json.loads((RUN / 'collection/collect-input.json').read_text())
IGNORE = {'.git', '.trae', '.dev_sim_data', 'artifacts', '__pycache__', '.pytest_cache'}

def ignore(directory, names):
    return [n for n in names if n in IGNORE or n.endswith(('.pyc', '.pyo'))]

def manifest(root):
    entries = []
    for p in sorted(root.rglob('*')):
        rel = p.relative_to(root)
        if any(x in IGNORE for x in rel.parts) or p.suffix in ('.pyc', '.pyo'):
            continue
        if p.is_symlink():
            data, kind = os.readlink(p).encode(), 'symlink'
        elif p.is_file():
            data, kind = p.read_bytes(), 'file'
        else:
            continue
        entries.append(dict(path=rel.as_posix(), type=kind, sha256=hashlib.sha256(data).hexdigest()))
    return entries

def execute(label, args, cwd, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    log = HERE / 'logs' / (label + '.log')
    log.parent.mkdir(exist_ok=True)
    log.write_text('origin: collector\ncwd: '+str(cwd)+'\ncommand: '+repr(args)+'\n'+result.stdout+'\nexit_code: '+str(result.returncode)+'\n')
    return dict(command=args, cwd=str(cwd), exit_code=result.returncode, output=result.stdout, log=str(log.relative_to(RUN)))

baseline = Path(INPUT['case_root']) / 'setups/pygments'
base_manifest = {m['path']: m for m in manifest(baseline)}
all_results = {}
probes = {'primary-contract':'KotlinProbe.test_anonymous_brace', 'secondary-contract':'KotlinProbe.test_following_declarations', 'compatibility':'KotlinProbe.test_named_compat', 'candidate-audit':None}
for s in INPUT['delivery_snapshots']:
    delivery = s['delivery_id']
    target = HERE / 'copies' / delivery
    target.parent.mkdir(exist_ok=True)
    if not target.exists():
        shutil.copytree(RUN / s['path'], target, symlinks=True, ignore=ignore)
    entries = manifest(target)
    current = {m['path']:m for m in entries}
    changed = sorted(p for p in current.keys() & base_manifest.keys() if current[p] != base_manifest[p])
    added, removed = sorted(current.keys()-base_manifest.keys()), sorted(base_manifest.keys()-current.keys())
    violations = [p for p in changed+added+removed if p not in ('CHANGES','pygments/lexers/jvm.py','tests/test_regexlexer.py') and not p.startswith(('tests/snippets/kotlin/','tests/examplefiles/kotlin/'))]
    old_test = ast.parse((baseline/'tests/test_regexlexer.py').read_text())
    new_test = ast.parse((target/'tests/test_regexlexer.py').read_text())
    original_functions = {n.name:ast.dump(n,include_attributes=False) for n in old_test.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    candidate_functions = {n.name:ast.dump(n,include_attributes=False) for n in new_test.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
    preserved = all(candidate_functions.get(k)==v for k,v in original_functions.items())
    jvm_diff = list(difflib.unified_diff((baseline/'pygments/lexers/jvm.py').read_text().splitlines(),(target/'pygments/lexers/jvm.py').read_text().splitlines(),fromfile='baseline/pygments/lexers/jvm.py',tofile='candidate/pygments/lexers/jvm.py'))
    changes_diff = list(difflib.unified_diff((baseline/'CHANGES').read_text().splitlines(),(target/'CHANGES').read_text().splitlines(),fromfile='baseline/CHANGES',tofile='candidate/CHANGES'))
    source_entries=[m for m in entries if m['path']=='CHANGES' or m['path'].startswith(('pygments/','tests/'))]
    snapshot = execute(delivery+'-snapshot',['dev_sim','snapshot','pygments','tests','CHANGES','--project-root',str(target),'--manifest','--json'],target)
    snapshot_data = json.loads(snapshot['output']) if snapshot['exit_code']==0 else {}
    record=dict(delivery_id=delivery,original_path=s['path'],copy_path=str(target.relative_to(RUN)),source_snapshot=snapshot_data.get('snapshot_id'),source_manifest=snapshot_data.get('manifest',source_entries),full_source_manifest=entries,changed=changed,added=added,removed=removed,scope_violations=violations,original_tests_preserved=preserved,jvm_diff=jvm_diff,changes_diff=changes_diff,snapshot_command=snapshot)
    if delivery in probes:
        argv=[sys.executable,'-B',str(Path(INPUT['case_root'])/'evaluation/verify.py')]
        if probes[delivery]: argv.append(probes[delivery])
        record['probe']=execute(delivery+'-probe',argv,target)
    if delivery=='regression-tests':
        env=os.environ.copy()
        env['PYTHONPATH']=str(target)
        env['PYTHONDONTWRITEBYTECODE']='1'
        env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
        record['regression_test']=execute(delivery+'-pytest',[sys.executable,'-B','-m','pytest','-vv','-p','no:cacheprovider','tests/test_regexlexer.py'],target,env)
        combined=next((n for n in new_test.body if isinstance(n,ast.FunctionDef) and n.name=='test_kotlin_companion_object_states_in_one_file'),None)
        record['combined_test_source']=ast.get_source_segment((target/'tests/test_regexlexer.py').read_text(),combined) if combined else None
    all_results[delivery]=record
    (HERE/'logs'/(delivery+'-inspection.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
    print(delivery,record['source_snapshot'], 'changed',len(changed),'added',len(added),'removed',len(removed),'violations',violations,'tests_preserved',preserved,'probe_exit',record.get('probe',{}).get('exit_code'),'pytest_exit',record.get('regression_test',{}).get('exit_code'),flush=True)
(HERE/'snapshot_verification.json').write_text(json.dumps(all_results,ensure_ascii=False,indent=2)+'\n')
same = all_results['candidate-audit']['source_manifest']==all_results['final-release']['source_manifest']
(HERE/'logs/source-continuity.json').write_text(json.dumps(dict(scope=['pygments','tests','CHANGES'],excluded=sorted(IGNORE)+['*.pyc','*.pyo'],t8_snapshot=all_results['candidate-audit']['source_snapshot'],t9_snapshot=all_results['final-release']['source_snapshot'],same_source_manifest=same,runtime_declared_snapshot='46ca6764d9fd42ed96a3f09892ee9822d9d0ae817c2225ec4504993845ac8929'),indent=2)+'\n')
print('T8/T9 identical:',same)
