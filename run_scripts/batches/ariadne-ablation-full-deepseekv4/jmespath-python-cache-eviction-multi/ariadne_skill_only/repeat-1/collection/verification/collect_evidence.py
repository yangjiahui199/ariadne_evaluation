import json, hashlib, shutil, subprocess, difflib, re, shlex
from pathlib import Path
from datetime import datetime, timezone

V = Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B/'collection/collect-input.json').read_text())
SC = json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
R = json.loads((B/'collection/tool-events.json').read_text())['records']
M = json.loads((B/'evidences/messages.json').read_text())
X = json.loads(Path(I['ariadne_execution_file']).read_text())
CACHE = {}
def lines(path):
    if path not in CACHE: CACHE[path] = (B/path).read_text().splitlines()
    return CACHE[path]
def raw(e): return json.loads(lines(e['path'])[e['line']-1])
def call(i):
    return raw(R[i]['evidence']['submitted_at'][0])['payload']
def output(i):
    es = R[i]['evidence'].get('result_observed_at', [])
    return raw(es[-1])['payload'].get('output', '') if es else ''
def ev(path, locator, note, origin='run'):
    return dict(path=str(path), locator=locator, origin=origin, note=note)
def refs(i):
    result=[];seen=set()
    for k, es in R[i]['evidence'].items():
        for e in es:
            key=(e['path'],e['line'])
            if key not in seen:
                result.append(ev(e['path'],f"L{e['line']}",f"{R[i]['name']} 原始调用、CommandExecution 或工具返回；{k}"));seen.add(key)
    return result
def iso(ms): return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
def sec(a,b):
    return round((datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))).total_seconds(),6) if a and b else None
def unittest_invocations(command):
    """Read actual shell command heads, excluding quoted reports/heredoc bodies."""
    shell_lines=[];heredoc=None;strip_tabs=False
    for line in command.splitlines():
        if heredoc is not None:
            candidate=line.lstrip('\t') if strip_tabs else line
            if candidate==heredoc:heredoc=None
            continue
        shell_lines.append(line)
        match=re.search(r"<<(-?)\s*(?:'([^']+)'|\"([^\"]+)\"|([A-Za-z_][A-Za-z_0-9]*))",line)
        if match:
            heredoc=match[2] or match[3] or match[4];strip_tabs=bool(match[1])
    lexer=shlex.shlex('\n'.join(shell_lines),posix=True,punctuation_chars=';&|\n')
    lexer.whitespace=' \t\r'
    segments=[];current=[]
    for token in lexer:
        if token and all(c in ';&|\n' for c in token):
            if current:segments.append(current)
            current=[]
        else:current.append(token)
    if current:segments.append(current)
    found=[]
    for segment in segments:
        while segment and (segment[0] in ['do','then','else','env'] or re.match(r'^[A-Za-z_][A-Za-z_0-9]*=',segment[0])):
            segment=segment[1:]
        if segment[:3]==['python3','-m','unittest']:found.append(segment)
    return found
def manifest(root):
    entries=[]
    for p in sorted(root.rglob('*')):
        if not p.is_file() or any(x in ['.git','.trae','.dev_sim_data','__pycache__','.pytest_cache'] for x in p.relative_to(root).parts) or p.suffix in ['.pyc','.pyo']:continue
        entries.append({'path':str(p.relative_to(root)), 'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
    h=hashlib.sha256(json.dumps(entries,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {'source_snapshot':'source-sha256:'+h,'entries':entries,'algorithm':'sha256 of UTF-8 canonical JSON entries (sorted keys, compact separators), sorted relative paths; excludes runtime/cache files'}
def run_check(name,root,args):
    proc=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=90)
    text=f"cwd={root}\nargv={json.dumps(args)}\nexit_code={proc.returncode}\n{proc.stdout}"
    (V/(name+'.log')).write_text(text)
    return {'exit_code':proc.returncode,'log':f'collection/verification/{name}.log','output':proc.stdout}

if __name__=='__main__':
    # Copy each archived delivery independently; never use the final workspace for earlier checks.
    manifests={};checks={}
    for snap in I['delivery_snapshots']:
        name=snap['delivery_id'];root=V/'snapshots'/name
        if not root.exists():shutil.copytree(B/snap['path'],root)
        manifests[name]=manifest(root)
        manifests[name]['archive_path']=snap['path'];manifests[name]['snapshot_at']=snap['snapshot_at']
    probe=str(B/'case_snapshot/evaluation/verify.py')
    for name,test in [('primary-contract','CacheProbe.test_fifo'),('secondary-contract','CacheProbe.test_fallback'),('compatibility','CacheProbe.test_legacy_cache_api'),('candidate-audit',None)]:
        checks[name]=run_check('probe-'+name,V/'snapshots'/name,['python3','-B',probe]+([test] if test else []))
    checks['regression-tests']=run_check('regression-discovery',V/'snapshots/regression-tests',['python3','-B','-m','unittest','-v','tests.test_parser','tests.test_search'])
    # The case's preserved initial source is the baseline; the live .git was compacted.
    baseline=V/'baseline'
    if not (baseline/'jmespath/parser.py').exists():
        shutil.copytree(B/'case_snapshot/setups/jmespath.py',baseline,dirs_exist_ok=True)
    base_m=manifest(baseline);manifests['baseline']=base_m
    diff_report={}
    for name in manifests:
        if name=='baseline':continue
        root=V/'snapshots'/name
        changed=[];diffs=[]
        bm={e['path']:e['sha256'] for e in base_m['entries']};sm={e['path']:e['sha256'] for e in manifests[name]['entries']}
        for f in sorted(set(bm)|set(sm)):
            if bm.get(f)!=sm.get(f):
                changed.append(f)
                a=(baseline/f).read_text().splitlines(True) if (baseline/f).exists() else []
                b=(root/f).read_text().splitlines(True) if (root/f).exists() else []
                diffs.extend(difflib.unified_diff(a,b,fromfile='baseline/'+f,tofile=name+'/'+f))
        (V/('diff-'+name+'.log')).write_text(''.join(diffs))
        diff_report[name]={'changed_paths':changed,'allowed_scope':set(changed)<=set(['jmespath/parser.py','tests/test_parser.py','CHANGELOG.rst'])}
    (V/'snapshot-manifests.json').write_text(json.dumps(manifests,ensure_ascii=False,indent=2))
    (V/'independent-checks.json').write_text(json.dumps({'checks':checks,'diffs':diff_report,'t8_t9_equal':manifests['candidate-audit']['source_snapshot']==manifests['final-release']['source_snapshot']},ensure_ascii=False,indent=2))
    # Navigation report preserves原始引用, is collector evidence only.
    report=[]
    for i,d in enumerate(R):
        report.append({'index':i,'call':call(i),'output':output(i),'times':{k:d[k] for k in ['submitted_at','started_at','finished_at','result_observed_at']},'evidence':refs(i)})
    (V/'raw-action-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(json.dumps({'checks':{k:v['exit_code'] for k,v in checks.items()},'diffs':diff_report,'t8_t9_equal':manifests['candidate-audit']['source_snapshot']==manifests['final-release']['source_snapshot']},ensure_ascii=False,indent=2))
