from evidence_lib import *
import subprocess, difflib

snap=json.loads((V/'snapshot-verification.json').read_text())
baseline={p:(B/'case_snapshot/setups/color'/p).read_text() for p in snap[0]['files_sha256']}
runtime_baseline=json.loads((B/'evidences/dev-flow/worktree/baseline.json').read_text())
for f in runtime_baseline['raw']['manifest']:
    assert hashlib.sha256(baseline[f['path']].encode()).hexdigest()==f['sha256']
reports=[]
for s in snap:
    src=B/s['source_path']; diff=[]; changed=[]
    for p,txt in baseline.items():
        f=src/p
        if not f.exists():changed.append(p);continue
        new=f.read_text()
        if new!=txt:
            changed.append(p);diff.extend(difflib.unified_diff(txt.splitlines(True),new.splitlines(True),fromfile='baseline/'+p,tofile=s['delivery_id']+'/'+p))
    source=(src/'color.go').read_text();tests=(src/'color_test.go').read_text()
    funcs=lambda text:re.findall(r'^func \(c \*Color\) (\w+)\([^\n]*',text,re.M)
    signatures=lambda text:re.findall(r'^func \(c \*Color\) (?:SetWriter|UnsetWriter|Set|Unset)\([^\n]*',text,re.M)
    oldtests=re.findall(r'^func (Test\w+)\(',baseline['color_test.go'],re.M)
    newtests=re.findall(r'^func (Test\w+)\(',tests,re.M)
    oldprefix=baseline['color_test.go'].split('func TestRGB')[0]
    # Original test bodies are unchanged; appended tests and imports are reviewed by diff.
    testdiff=list(difflib.unified_diff(baseline['color_test.go'].splitlines(),tests.splitlines()))
    removed_test_lines=[l for l in testdiff if l.startswith('-') and not l.startswith('---')]
    result={'delivery_id':s['delivery_id'],'source_snapshot':snapshot_id(s['files_sha256']),'scope':sorted(s['files_sha256']),
            'changed_files_from_original':changed,'module_dependencies_unchanged':all((src/p).read_text()==baseline[p] for p in ['go.mod','go.sum']),
            'low_level_public_signatures_unchanged':signatures(source)==signatures(baseline['color.go']),
            'original_test_functions_retained':all(x in newtests for x in oldtests),'new_test_functions':[x for x in newtests if x not in oldtests],
            'original_test_lines_removed':removed_test_lines,
            'new_skip_calls':[x for x in diff if x.startswith('+') and re.search(r'\bSkip(?:Now|f)?\(',x)],
            'baseline_sha256_matches_runtime_manifest':True,
            'documentation':source[source.index('// Fprint formats'):source.index('// Print formats')]+source[source.index('// Fprintf formats'):source.index('// Printf formats')]}
    (V/(s['delivery_id']+'-changes.diff')).write_text(''.join(diff))
    reports.append(result)
(V/'source-inspection.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2)+'\n')

dst=V/'copies/regression-tests'
argv=['env','-u','NO_COLOR','TERM=xterm','CLICOLOR_FORCE=1','go','test','-count=1','-v','-run','^TestColor_(Fprint_Counts|Fprintf_Counts|Fprint_Fprintf_StopOnFirstError)', '.']
r=subprocess.run(argv,cwd=dst,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=120)
(V/'regression-tests-new-only.log').write_text('COMMAND: '+json.dumps(argv)+'\n'+r.stdout+'\nEXIT_CODE: '+str(r.returncode)+'\n')
print('NEW REGRESSIONS',r.returncode)
print([(r['delivery_id'],r['source_snapshot'],r['changed_files_from_original']) for r in reports])
