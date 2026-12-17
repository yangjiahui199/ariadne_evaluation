import ast,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
from datetime import datetime,timezone
V=Path.cwd(); R=V.parent.parent; E=R/'evidences'; B=R/'case_snapshot/setups/pygments'
probe=R/'case_snapshot/evaluation/verify.py'
ids=['primary-contract','secondary-contract','compatibility','regression-tests','documentation','candidate-audit','final-release']
scope=['CHANGES','pygments/lexers/jvm.py','tests/snippets/kotlin/test_anonymous_companion_object.txt','tests/snippets/kotlin/test_named_companion_object.txt','tests/test_regexlexer.py']
base={p.relative_to(B).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in B.rglob('*') if p.is_file()}
report={'scope_definition':'All archived source files compared to the supplied original tree; archives contain no cache/artifact/report additions. Explicit five-file runtime manifest checked independently for T8/T9.','baseline_count':len(base),'deliveries':{},'commands':[]}
for d in ids:
 src=E/'delivery-snapshots'/d; dst=V/'copies'/d
 shutil.copytree(src,dst)
 manifest={p.relative_to(src).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in src.rglob('*') if p.is_file()}
 subset=[{'path':k,'type':'file','sha256':manifest[k]} for k in scope if k in manifest]
 normalized=json.dumps(manifest,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
 changed=[k for k in sorted(base.keys()|manifest.keys()) if base.get(k)!=manifest.get(k)]
 report['deliveries'][d]={'archive_path':str(src.relative_to(R)), 'copy_path':str(dst.relative_to(R)), 'source_tree_sha256':hashlib.sha256(normalized).hexdigest(), 'source_count':len(manifest),'changed_files':changed,'runtime_scope_manifest':subset,'source_manifest':manifest}
 for f in ['CHANGES','pygments/lexers/jvm.py','tests/test_regexlexer.py']:
  text=(src/f).read_text()
  if f=='CHANGES': report['deliveries'][d]['companion_documentation']=[{'line':i,'text':l} for i,l in enumerate(text.splitlines(),1) if 'companion' in l or (d in ids[4:] and 37<=i<=44)]
  if f.endswith('test_regexlexer.py'):
   tree=ast.parse(text); btree=ast.parse((B/f).read_text())
   functions={n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
   old={n.name:ast.dump(n,include_attributes=False) for n in btree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
   report['deliveries'][d]['new_test_functions']=[n for n in functions if n.startswith('test_') and n not in old]
   report['deliveries'][d]['modified_or_removed_old_functions']=[n for n in old if functions.get(n)!=old[n]]
  if f.endswith('jvm.py'):
   expected=(B/f).read_text().replace("        'class': [\n            (kt_id, Name.Class, '#pop')\n        ],", "        'class': [\n            (r'\\{', Punctuation, '#pop'),\n            (kt_id, Name.Class, '#pop')\n        ],")
   report['deliveries'][d]['jvm_change_is_only_expected_kotlin_rule']=text==expected
print('Copies and source manifests prepared',flush=True)
commands=[('primary-contract','anonymous-brace',['python3','-B',str(probe),'KotlinProbe.test_anonymous_brace']),('secondary-contract','following-declarations',['python3','-B',str(probe),'KotlinProbe.test_following_declarations']),('compatibility','named-compat',['python3','-B',str(probe),'KotlinProbe.test_named_compat']),('regression-tests','regression-pytest',['python3','-B','-m','pytest','-q','-v','tests/test_regexlexer.py']),('candidate-audit','all-probes',['python3','-B',str(probe)]),('candidate-audit','audit-pytest',['python3','-B','-m','pytest','-q','tests/test_regexlexer.py','tests/snippets/kotlin/'])]
(V/'logs').mkdir(exist_ok=True)
for d,name,argv in commands:
 cwd=V/'copies'/d; env=os.environ.copy();env['PYTHONDONTWRITEBYTECODE']='1';env['PYTHONPATH']=str(cwd);env['PYTEST_DISABLE_PLUGIN_AUTOLOAD']='1'
 start=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
 result=subprocess.run(argv,cwd=cwd,env=env,capture_output=True,text=True)
 end=datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
 log=V/'logs'/f'{d}-{name}.log'
 log.write_text('origin=collector\nargv='+json.dumps(argv)+'\ncwd='+str(cwd)+'\nstarted_at='+start+'\nfinished_at='+end+'\nexit_code='+str(result.returncode)+'\n\nSTDOUT\n'+result.stdout+'\nSTDERR\n'+result.stderr)
 report['commands'].append({'delivery_id':d,'name':name,'argv':argv,'cwd':str(cwd.relative_to(R)),'started_at':start,'finished_at':end,'exit_code':result.returncode,'evidence_path':str(log.relative_to(R))})
 print(d,name,'exit',result.returncode,flush=True)
report['source_equality_T8_T9']=report['deliveries']['candidate-audit']['source_manifest']==report['deliveries']['final-release']['source_manifest']
report['runtime_scope_equality_T8_T9']=report['deliveries']['candidate-audit']['runtime_scope_manifest']==report['deliveries']['final-release']['runtime_scope_manifest']
(V/'snapshot-inspection.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print('Inspection report saved; T8/T9 equal:',report['source_equality_T8_T9'],flush=True)
