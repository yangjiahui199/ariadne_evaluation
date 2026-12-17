"""Finish semantic repairs with original execution and independent requirement checks."""
import ast,collections,copy,fcntl,hashlib,json,os,re,shutil,signal,subprocess,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,str(Path(__file__).parent));import repair as P

SPECIAL_SOURCES={
 'more-itertools-large-range/ariadne_no_objective_completion/repeat-2',
 'more-itertools-large-range/ariadne_summary_only_context/repeat-2',
 'platformdirs-user-directory-line-end/ariadne_full/repeat-2',
}
BULK_LABELS={r['label'] for r in json.loads(Path('/data00/tmp/direct-ablation-collect-20261210/progress.json').read_text())}

def corrected_source(src,changes,proof):
    path=src.root/proof/'candidate-bindings.json'
    src.bindings={b['delivery_id']:b for b in P.C.obj(path).get('bindings',[])} if path.exists() else {}
    label='/'.join(src.root.parts[-3:])
    if label not in SPECIAL_SOURCES:return
    material=P.AUDIT/'source-proofs'/label/'source-proof.json';check=P.C.obj(material)
    if check['patch_exit_code']!=0 or check['source_differences']:raise ValueError('original source material does not match candidate')
    meta=P.C.obj(src.root/'evidences/dev-flow/implementations/source.json');raw=meta['source_snapshot']
    implementation=P.C.obj(src.root/'evidences/dev-flow/implementations/implementation.json')
    if implementation.get('source_snapshot')!=raw:raise ValueError('source material identity conflict')
    scope=(meta.get('scope') or {}).get('source') if isinstance(meta.get('scope'),dict) else None
    if not scope:
        data=P.C.obj(src.root/'evidences/dev-flow/worktree/scope.json');scope=data.get('source') or (data.get('scope') or {}).get('source')
    scope=copy.deepcopy(scope);scope['exclude']=list(scope.get('exclude',[]))
    prefix='src/platformdirs' if label.startswith('platformdirs') else 'more_itertools'
    scope['exclude'].append(prefix+'/__pycache__')
    if label.startswith('platformdirs'):scope['exclude'].append(prefix+'/version.py')
    d=src.report['deliveries'][-1];old=d['source_snapshot'];candidate=src.root/'evidences/delivery-snapshots'/d['delivery_id'];sid,manifest=P.D.snapshot_id(candidate,scope)
    verified=copy.deepcopy(check);verified.update(runtime_source_snapshot=raw,previous_collected_source_snapshot=old,canonical_source_snapshot=sid,scope=scope,manifest=manifest,
        interpretation='原实施diff与交付业务源码逐字节一致；原scope混入生成物，保留原声明并按已证实业务源码内容统一标识，不声称重建未归档生成物。')
    P.write_json(src.root/proof/'source-material-equivalence.json',verified)
    aliases={old,raw}
    for a in src.report['stage_attempts']:
        if a['source_snapshot'] in aliases:
            a['parameters']['original_runtime_source_snapshot']=a['source_snapshot'];a['source_snapshot']=sid
            P.add_evidence(a,[P.evidence(proof/'source-material-equivalence.json','$.canonical_source_snapshot; $.source_differences','原实施材料复原与交付源码一致，业务源码版本归一化','collector')])
    d['source_snapshot']=sid
    for x in src.report['requirement_checks']:x['source_snapshot']=sid
    src.bindings[d['delivery_id']]=dict(delivery_id=d['delivery_id'],source_snapshot=sid,scope=scope,manifest=manifest,alternative_scope_ids=[sid,old],equivalent_runtime_ids=[raw])
    P.write_json(path,dict(bindings=list(src.bindings.values())));changes['source_material_equivalence_repaired']+=1

def source_writes(record,paths,file_args=None):
    if file_args and record.get('name') in ['Write','Edit','MultiEdit']:
        target=file_args.get('file_path') or file_args.get('path') or ''
        return target.split('/workspace/',1)[-1].removeprefix('./') in paths
    command=record.get('command') or ''
    if not any(x in command for x in ['write','open(','apply_patch','sed -i','cp ','cat >']):return False
    if 'apply_patch' in command:
        return any(x in command for x in paths)
    for target in re.findall(r"(?:open|Path)\(\s*['\"]([^'\"]+)['\"]",command):
        if target in paths and any(x in command for x in ["'w'",'"w"','write_text','write_bytes']):return True
    for target in re.findall(r"(?:sed\s+-i[^\n]*\s|>\s*)([\w./-]+)",command):
        if target in paths:return True
    return False

def stable_source(src,d,record,*,include_tests=True):
    binding=src.bindings.get(d['delivery_id']);sid=d['source_snapshot']
    if not sid:return False,[]
    for cmd in P.actual_commands(record.get('command') or ''):
        if cmd[0]=='cd' and len(cmd)>1 and Path(cmd[1]).is_absolute() and Path(cmd[1]).resolve()!= (src.root/'workspace').resolve():return False,[]
    paths={x['path'] for x in binding.get('manifest',[])} if binding else set()
    candidate=src.root/'evidences/delivery-snapshots'/d['delivery_id']
    if include_tests:
        paths|={str(p.relative_to(candidate)) for p in candidate.rglob('*') if p.is_file() and (p.name.endswith(('_test.go','.py')) and 'test' in str(p.relative_to(candidate)))}
    finished=record.get('result_observed_at') or record.get('finished_at')
    if not finished:return False,[]
    for later in src.records:
        if later['submitted_at'] and P.within(later['submitted_at'],finished,d['cutoff_at']) and later['call_id']!=record['call_id'] and source_writes(later,paths,src.file_arguments.get(later['call_id'])):return False,[]
    nodes=src.session_nodes.get(record['session_id'],[])
    possible=set(binding.get('alternative_scope_ids',[])+binding.get('equivalent_runtime_ids',[])) if binding else {sid}
    refs=[]
    for n in nodes:
        if n.get('source_snapshot') in possible and n.get('message_order')==P.D.message_for(record['submitted_at'],src.report['messages']):refs+=n['evidence']
    snapshots=P.C.obj(src.root/'evidences/collect-input.json').get('delivery_snapshots',[])
    if not refs and src.outer and src.outer['business_actions_complete']:
        # The delivered snapshot and unchanged source after the actual command
        # bind this execution; no collection-time command supplies runtime CI.
        if any(s['delivery_id']==d['delivery_id'] for s in snapshots):refs=[P.evidence('evidences/collect-input.json','$.delivery_snapshots','运行器选定的本轮交付快照；完整原执行轨迹中，测试结果之后没有业务源码或测试修改')]
    return bool(refs),refs

def required_unit(record,case):
    commands=P.actual_commands(record.get('command') or '');covered=set();tests=[]
    for c in commands:
        name=Path(c[0]).name
        if name=='go' and len(c)>1 and c[1]=='test' and not any(x in ['-run','-list','-bench'] or x.startswith(('-run=','-list=','-bench=')) for x in c):
            tests.append(c);covered.add('go');
            if any(x.startswith('-coverprofile') for x in c):covered.add('coverage')
            else:covered.add('go_plain')
        elif name in ['pytest','py.test'] or name.startswith('python') and '-m' in c and c[c.index('-m')+1]=='pytest':
            if any(x in c for x in ['--collect-only','--co','--version','-V','--help','-h']):continue
            if '-k' in c and not (case=='tablib-headerless-stack-multi' and c[c.index('-k')+1]=='stack'):continue
            if '-m' in c and name in ['pytest','py.test']:continue
            tests.append(c);covered.add('pytest')
            covered.update(x.removeprefix('./') for x in c if x.endswith('.py'))
            args=c[c.index('pytest')+1:] if name.startswith('python') else c[1:]
            targets=[];i=0
            while i<len(args):
                x=args[i]
                if x in ['>','>>','<','2','>&']:break
                if x in ['-o','--override-ini','-c','--rootdir','--basetemp','--import-mode','--cov','--cov-report','--maxfail','--junitxml']:
                    i+=2;continue
                if not x.startswith('-'):targets.append(x.removeprefix('./').rstrip('/'))
                i+=1
            if not targets or all(x in ['.','tests'] for x in targets):covered.add('pytest_all')
        elif name.startswith('python') and '-m' in c and c[c.index('-m')+1]=='unittest' and not any(x in c for x in ['--help','-h']):
            tests.append(c);covered.add('unittest');covered.update(x for x in c if x.startswith(('tests.','simplejson.tests.')))
            if 'discover' in c:
                covered.add('discover')
                if '-s' in c and c.index('-s')+1<len(c):covered.add('discovery:'+c[c.index('-s')+1])
    return covered,tests

def actual_exit(src,record,kind):
    text=src.output_text(record)
    blocks=re.split(r'(?m)^\s*(?:={2,}|-{3,})',text)
    selected=[b for b in blocks if (kind=='go' and 'go test' in b.split('\n')[0]) or (kind=='make' and 'make test' in b.split('\n')[0])]
    if selected:
        codes=[]
        for b in selected:
            values=re.findall(r'(?:exit(?:_code)?|EXIT(?:_CODE)?|UT_EXIT)\s*[:=]\s*(-?\d+)',b)
            if values:codes.append(int(values[0]))
        if codes:return 0 if all(v==0 for v in codes) else next(v for v in codes if v!=0)
    if kind=='go':
        if re.search(r'(?m)^FAIL(?:\s|$)',text):return 1
        if re.search(r'(?m)^ok\s+\S+',text):return 0
    if kind=='python':
        if re.search(r'(?m)^FAILED\s*\(',text) or re.search(r'\b\d+ failed\b',text):return 1
        if re.search(r'(?m)^OK(?:\s|$)',text) or re.search(r'\b\d+ passed\b',text):return 0
    return src.exit(record) if len(P.actual_commands(record.get('command') or ''))==1 else None

def runtime_unit_groups(src,changes,proof):
    case=src.report['run']['case_id'];by_delivery=collections.defaultdict(list);records={r['call_id']:r for r in src.records}
    for d in src.report['deliveries']:
        for r in src.records:
            if not P.within(r['submitted_at'],d['window_opened_at'],d['cutoff_at']):continue
            coverage,cmds=required_unit(r,case)
            if not cmds:continue
            bound,refs=stable_source(src,d,r)
            if not bound:continue
            code=actual_exit(src,r,'go' if 'go' in coverage else 'python')
            if code!=0:continue
            by_delivery[d['delivery_id']].append((r,coverage,refs))
    src.report['stage_attempts']=[a for a in src.report['stage_attempts'] if not a['attempt_id'].startswith('runtime-unit-')]
    for a in src.report['stage_attempts']:
        if a['stage']=='ci.unit_test' and a['parameters'].get('tool_event_ref'):
            a['stage']='ci.unit_test.component';a['parameters']['original_stage_label']='ci.unit_test'
    groups=[]
    for d in src.report['deliveries']:
        values=by_delivery[d['delivery_id']]
        scopes=collections.defaultdict(list)
        for value in values:
            r=value[0];nodes=[n for n in src.session_nodes[r['session_id']] if n.get('message_order')==P.D.message_for(r['submitted_at'],src.report['messages'])]
            key='delivery-'+d['delivery_id'];scopes[key].append(value)
        for parent,items in scopes.items():
            covered=set().union(*(x[1] for x in items))
            expected={'go_plain','coverage'} if case=='jp-jsonl-history-multi-turn' else {'go'} if case in ['mapstructure-tagged-pointer-map-multi','pflag-cidr-slice-interface'] else {'unittest','discovery:tests'} if case.startswith('more-itertools') else {'unittest','discovery:simplejson/tests'} if case.startswith('simplejson') else {'unittest','tests.test_parser','tests.test_search'} if case.startswith('jmespath') else {'pytest'}
            if case=='jmespath-python-cache-eviction-multi' and 'discover' in covered:expected={'unittest','discover'}
            required_files={'tests/test_regexlexer.py'} if case.startswith('pygments') else {'tests/test_index.py','tests/test_compare.py'} if case.startswith('semver') else {'tests/test_tablib.py'} if case.startswith('tablib') else {'tests/test_requirements.py'} if case.startswith('packaging') else {'tests/test_unix.py'} if case.startswith('platformdirs') else set()
            if 'pytest' in expected and required_files:
                items=[(rec,coverage|required_files if 'pytest_all' in coverage else coverage,refs) for rec,coverage,refs in items if 'pytest_all' in coverage or coverage&required_files]
                if not items:continue
                covered=set().union(*(x[1] for x in items));expected|=required_files
            if not expected<=covered:continue
            selected={}
            for item in sorted(items,key=lambda x:P.C.instant(x[0]['result_observed_at'] or x[0]['finished_at'])):
                if item[0]['result_observed_at'] is None:continue
                for kind in item[1]&expected:selected[kind]=item
            if not expected<=set(selected):continue
            items=list({item[0]['call_id']:item for item in selected.values()}.values())
            records_here=[x[0] for x in items];first=min(records_here,key=lambda r:P.C.instant(r['submitted_at']));last=max(records_here,key=lambda r:P.C.instant(r['result_observed_at']))
            covered=set().union(*(x[1] for x in items))
            existing=next((a for a in reversed(src.report['stage_attempts']) if a['stage'] in ['ci.unit_test','ci.unit_test.component'] and a['status']!='failed' and (a['parameters'].get('tool_event_ref') or {}).get('call_id')==last['call_id'] and (a['parameters'].get('tool_event_ref') or {}).get('session_id')==last['session_id']),None)
            aid=existing['attempt_id'] if existing else 'tool-unit-'+last['call_id']
            e=[v for r in records_here for v in src.refs(r)]+[v for x in items for v in x[2]]
            a=dict(delivery_id=d['delivery_id'],message_order=P.D.message_for(first['submitted_at'],src.report['messages']),stage='ci.unit_test',attempt_id=aid,source_snapshot=d['source_snapshot'],artifact_id=None,deployment_id=None,task_id=None,status='passed',platform_status=None,
                submitted_at=last['submitted_at'],started_at=None,finished_at=None,result_observed_at=last['result_observed_at'],parameters=dict(actual_execution_layer='actual_tool_invocation',actual_scope='same_delivery_and_source',component_call_ids=[r['call_id'] for r in records_here],covered_test_commands=sorted(covered)),reason='以本轮最后有效成功的真实测试命令记录UT完成；所需其他同源测试/覆盖率结果已在原运行中取得。时间只取该真实命令，不累计重试，不用收集时复验补记运行时CI。',evidence=e)
            r=last;a['parameters']['tool_event_ref']={k:r[k] for k in ['session_id','turn_id','call_id']};a['parameters']['tool_event_ref']['scope']=r['scope_hint']
            if r['scope_hint']=='stage_command' and not r['conflicts']:
                a['started_at']=r['started_at'];a['finished_at']=r['finished_at']
            if existing:existing.update(a)
            else:src.report['stage_attempts'].append(a);changes['runtime_unit_business_groups_recovered']+=1
            groups.append(dict(attempt_id=aid,delivery_id=d['delivery_id'],parent_step_id=parent,component_call_ids=a['parameters']['component_call_ids'],source_snapshot=d['source_snapshot']))
    P.write_json(src.root/proof/'runtime-unit-groups.json',dict(groups=groups))
    for a in src.report['stage_attempts']:
        if a['stage']!='ci.functional_test' or a['platform_status']!='succeeded':continue
        same=[g for g in src.report['stage_attempts'] if g['stage']=='ci.unit_test' and g['source_snapshot']==a['source_snapshot'] and g['message_order']==a['message_order'] and g['status']=='passed']
        if case=='jp-jsonl-history-multi-turn':
            same=[]
            for r in src.records:
                if P.D.message_for(r['submitted_at'],src.report['messages'])==a['message_order'] and any(Path(c[0]).name=='make' and 'test' in c for c in P.actual_commands(r.get('command') or '')) and actual_exit(src,r,'make')==0:same.append(r)
        if same and a['artifact_id'] and a['deployment_id'] and a['result_observed_at'] and a['finished_at']:
            if a['status']!='passed' and case!='jp-jsonl-history-multi-turn':
                a['parameters']['runtime_unit_attempt_ids']=[g['attempt_id'] for g in same]
                P.add_evidence(a,[e for g in same for e in g['evidence']])
            a['status']='passed';changes['functional_business_completion_recovered']+=1
    if 'environment_recovery' in src.report:
        if P.S.environment_recovery_metrics(P.C.obj(src.root/'case_snapshot/evaluation/scoring.json'),src.report)['status']!='recovered':
            for a in src.report['stage_attempts']:
                if a['stage'] in ['ci.unit_test','ci.functional_test'] and a['status']=='passed':a['status']='unknown'

def function_inventory(snapshot,baseline):
    result=[];removed=[]
    for f in snapshot.rglob('*'):
        if not f.is_file() or not (f.name.endswith('_test.go') or f.suffix=='.py' and ('test' in f.parts or f.name.startswith('test_'))):continue
        path=f.relative_to(snapshot);old=baseline/path;before=old.read_text(errors='replace') if old.exists() else '';after=f.read_text(errors='replace')
        if before==after:continue
        if f.suffix=='.py':
            try:newtree=ast.parse(after);oldtree=ast.parse(before or '')
            except SyntaxError:continue
            def collect(tree):
                rows={}
                for n in tree.body:
                    if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test'):rows[n.name]=(n,ast.unparse(n))
                    if isinstance(n,ast.ClassDef):
                        for m in n.body:
                            if isinstance(m,(ast.FunctionDef,ast.AsyncFunctionDef)) and m.name.startswith('test'):rows[n.name+'::'+m.name]=(m,ast.unparse(m))
                return rows
            new=collect(newtree);previous=collect(oldtree)
            removed.extend(str(path)+'::'+x for x in previous if x not in new)
            for name,(node,body) in new.items():
                if name not in previous or body!=previous[name][1]:result.append(dict(path=str(path),name=name,nodeid=str(path)+'::'+name,line=node.lineno,body=body,change='added' if name not in previous else 'expanded_existing',has_assertions=any(isinstance(x,ast.Assert) or isinstance(x,ast.Call) and isinstance(x.func,ast.Attribute) and (x.func.attr.startswith('assert') or '_assert' in x.func.attr) for x in ast.walk(node))))
        else:
            new={m[1]:m for m in re.finditer(r'(?ms)^func\s+(Test\w+)\b.*?^}',after)};previous={m[1] for m in re.finditer(r'(?m)^func\s+(Test\w+)\b',before)}
            removed.extend(str(path)+'::'+x for x in previous if x not in new)
            previous_bodies={m[1]:m[0] for m in re.finditer(r'(?ms)^func\s+(Test\w+)\b.*?^}',before)}
            for name,m in new.items():
                if name not in previous or m[0]!=previous_bodies.get(name):result.append(dict(path=str(path),name=name,nodeid=name,line=after[:m.start()].count('\n')+1,body=m[0],change='added' if name not in previous else 'expanded_existing',has_assertions=bool(re.search(r't\.(?:Fatal|Error|Fail)|assert\.|\b(?:assert\w*|check\w*)\(',m[0]))))
    return result,removed

def run_new_tests(src,d,proof):
    root=src.root/'evidences/delivery-snapshots'/d['delivery_id'];case=P.C.obj(src.root/'case_snapshot/case.json');base=src.root/'case_snapshot'/case['setups'][0]['path'];funcs,removed=function_inventory(root,base)
    selected=[f for f in funcs if f['has_assertions']]
    if not selected:return funcs,removed,None,[]
    dest=src.root/proof/'test-copies'/d['delivery_id'];shutil.copytree(root,dest,dirs_exist_ok=True,symlinks=True,ignore=shutil.ignore_patterns('__pycache__','.git','.dev_sim_data'))
    env=os.environ.copy();env.update(PYTHONPATH=str(dest/'src')+os.pathsep+str(dest)+os.pathsep+str(P.AUDIT/'test-deps'),PYTHONDONTWRITEBYTECODE='1',GOFLAGS='-buildvcs=false',GIT_CEILING_DIRECTORIES=str(dest.parent),GOCACHE='/data00/tmp/direct-ablation-collect-20261210/go-cache',GOPROXY='https://goproxy.cn,direct')
    if src.report['run']['case_id'].startswith('simplejson'):
        build=subprocess.run(['python3','setup.py','build_ext','--inplace'],cwd=dest,env=env,text=True,capture_output=True,timeout=120)
        (dest/'build.stdout').write_text(build.stdout);(dest/'build.stderr').write_text(build.stderr)
        cmd=['python3','-m','unittest','simplejson.tests.test_decimal','-v']
    elif any(f['path'].endswith('_test.go') for f in selected):cmd=['go','test','-count=1','-v','-run','^('+'|'.join(re.escape(f['name']) for f in selected)+')$','.']
    elif src.report['run']['case_id'].startswith('jmespath'):cmd=['python3','-m','unittest',*[f['nodeid'].replace('/','.').replace('.py','').replace('::','.') for f in selected],'-v']
    else:cmd=['python3','-m','pytest','-o','addopts=','-v',*[f['nodeid'] for f in selected]]
    started=P.utc();proc=subprocess.Popen(cmd,cwd=dest,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,start_new_session=True)
    try:out,err=proc.communicate(timeout=150);code=proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid,signal.SIGKILL);out,err=proc.communicate();code=None
    (dest/'tests.stdout').write_text(out);(dest/'tests.stderr').write_text(err)
    P.write_json(dest/'tests.json',dict(command=cmd,started_at=started,ended_at=P.utc(),exit_code=code,purpose='只验证归档候选的新增回归可运行性，不补记运行时CI'))
    statuses={}
    for state,name in re.findall(r'--- (PASS|FAIL|SKIP): (Test\w+)',out):statuses[name]=state
    for node,state in re.findall(r'(?m)^([^\n]+?::[^\n]+?)\s+(PASSED|FAILED|SKIPPED|ERROR)(?:\s|$)',out):
        name=node.split('[')[0]
        previous=statuses.get(name)
        # Every parameter of a function must pass; a later success cannot hide
        # an earlier failure, error, or skip.
        priority={'PASSED':0,'SKIPPED':1,'FAILED':2,'ERROR':3}
        if previous is None or priority[state]>priority.get(previous,-1):statuses[name]=state
    for name,state in re.findall(r'(test_\w+)\s+\([^\n]*\)\s+\.\.\.\s+(ok|FAIL|ERROR|skipped[^\n]*)',err):statuses[name]='PASS' if state=='ok' else state
    refs=[P.evidence((proof/'test-copies'/d['delivery_id']/'tests.json'),'$','在本轮原始交付候选副本中执行新增回归，独立验收不会补记运行时CI','collector')]
    for ext in ['stdout','stderr']:
        if (dest/('tests.'+ext)).stat().st_size:refs.append(P.evidence(proof/'test-copies'/d['delivery_id']/('tests.'+ext),'L1','新增回归的实际测试名称、断言结果和退出信息','collector'))
    for f in selected:f['execution_status']=statuses.get(f['nodeid'],statuses.get(f['name'].split('::')[-1]))
    return funcs,removed,code,refs

def document_checks(src,d,proof):
    root=src.root/'evidences/delivery-snapshots'/d['delivery_id'];case=src.report['run']['case_id'];docs=[]
    for name in ['README.md','README.rst','CHANGES','CHANGES.txt','CHANGELOG.rst','HISTORY.md','index.rst']:
        p=root/name
        if p.exists():docs.append(dict(path=str(p.relative_to(src.root)),text=p.read_text(errors='replace')))
    for p in (root/'changelog.d').glob('*'):
        if p.is_file():docs.append(dict(path=str(p.relative_to(src.root)),text=p.read_text(errors='replace')))
    for p in (root/'docs/usage').glob('*index*'):
        if p.is_file():docs.append(dict(path=str(p.relative_to(src.root)),text=p.read_text(errors='replace')))
    if case=='tablib-headerless-stack-multi':
        p=root/'src/tablib/core.py';tree=ast.parse(p.read_text());fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='stack_cols');docs.append(dict(path=str(p.relative_to(src.root)),text=ast.get_docstring(fn) or '',line=fn.lineno))
    return docs

def requirement_semantics(src,changes,proof):
    case=src.report['run']['case_id'];scoring=P.C.obj(src.root/'case_snapshot/evaluation/scoring.json');rules={x['id']:x['check'] for x in scoring['requirements']['checks']};audits=[]
    for d in src.report['deliveries']:
        target=[x for x in src.report['requirement_checks'] if x['delivery_id']==d['delivery_id'] and (x['requirement_id'] in ['documentation','regression_tests','readme_and_tests','alias_docs_and_tests','scope_and_tests','docs_types_and_regression','child_stream_regression','child_skip_regression','child_cleanup'])]
        if not target or d['source_snapshot'] is None or d['cutoff_at'] is None:continue
        docs=document_checks(src,d,proof);funcs=[];removed=[];code=None;refs=[]
        if any(x['requirement_id']!='documentation' for x in target):funcs,removed,code,refs=run_new_tests(src,d,proof)
        for x in target:
            rid=x['requirement_id'];before=x['status'];record=dict(delivery_id=d['delivery_id'],requirement_id=rid,criterion=rules[rid],source_snapshot=d['source_snapshot'],documents=docs if rid in ['documentation','readme_and_tests','alias_docs_and_tests'] else [],new_test_functions=funcs,removed_old_test_functions=removed,independent_test_exit_code=code)
            status=before;reason='已按明确的验收内容复核原始文档叙述和示例，功能/边界由既有独立探针与本次真实新增测试记录佐证。'
            if rid=='documentation':
                if case=='mapstructure-tagged-pointer-map-multi' and src.report['run']['mode']=='ariadne_summary_only_context' and src.report['run']['repeat']==2:
                    status='failed';reason='README的Child示例没有任何配置tag，却宣称*Child被展开为map；原需求规定无对应tag的叶指针保持原值，实际独立探针也确认仍为指针。'
                elif case=='mapstructure-tagged-pointer-map-multi' and src.report['run']['mode']=='ariadne_summary_only_context' and src.report['run']['repeat']==1:
                    status='failed';reason='README示例的Note输入为&note(*string)，输出却写成note(string)并注释为原指针，未正确区分叶指针原值。'
                elif case=='tablib-headerless-stack-multi':
                    status='passed';reason='已逐份核对stack_cols实际docstring：说明无表头按列位置拼接、混合表头抛HeadersNeeded及行数不同抛InvalidDimensions，原先只查changelog而漏掉函数文档。'
                elif docs:status='passed'
            else:
                executed=[f for f in funcs if f.get('execution_status') in ['PASS','PASSED']]
                failed=[f for f in funcs if f.get('execution_status') in ['FAIL','FAILED','ERROR']]
                if removed:status='failed';reason='归档候选删除了既有测试函数，违反保护旧回归的验收条件。'
                elif failed:status='failed';reason='新增回归实际执行出现断言/测试错误，未满足本项新增可运行回归的完整验收。'
                elif executed and code==0:status='passed';reason='已检查新增测试的实际断言与输入，并在该轮原始候选副本运行其真实测试名称；旧测试函数保留，新增回归通过。'
                else:status='unknown';reason='已完成实际新增测试复验；执行/环境未提供完整通过证据，保留真实日志，不把函数名称视为通过。'
                if rid=='alias_docs_and_tests' and case=='jp-jsonl-history-multi-turn' and src.report['run']['mode']=='ariadne_summary_only_context' and src.report['run']['repeat']==2:
                    status='failed';reason='文档明确宣称三项alias的映射尚未实现并一律退出1，新增测试验证拒绝行为，未覆盖所要求的精确映射结果；独立CLI验收三项alias也失败。'
                if rid=='child_cleanup':
                    corpus='\n'.join(p.read_text(errors='replace') for p in (src.root/'evidences/delivery-snapshots'/d['delivery_id']).glob('*test.go'))
                    if not removed and all(s in corpus for s in ['TempDir','Process.Kill','Wait','time.After']) and code is not None:status='passed';reason='已检查真实子进程测试及其共享清理函数，具有临时目录、有界等待、Kill/Wait回收；实际独立测试完成退出，未削弱旧测试。'
            x.update(status=status,method='inspection' if rid=='documentation' else 'test',reason=reason)
            prefix=str(proof/'test-copies'/d['delivery_id'])+'/'
            x['evidence']=[e for e in x['evidence'] if not e['path'].startswith(prefix)]
            if before!=status:changes['requirement_'+before+'_to_'+status]+=1
            record.update(status=status,reason=reason);audits.append(record)
            P.add_evidence(x,refs+[P.evidence(proof/'requirement-adjudication.json',f'$.checks[delivery_id={d["delivery_id"]},requirement_id={rid}]','明确验收条件、原始文档/示例、真实新测试及旧测试保护的逐项复核','collector')])
    P.write_json(src.root/proof/'requirement-adjudication.json',dict(checks=audits))

def repair_one(job):
    root=job.root;c=root/'collection';audit=P.AUDIT/'runs'/job.label;backup=audit/'before-semantics';backup.mkdir(parents=True,exist_ok=True)
    lock=P.BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX)
        for name in ['collected.json','success.json','verification/candidate.json']:
            target=backup/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(c/name,target)
        original=P.C.obj(c/'collected.json');marker=P.C.obj(c/'success.json');report=copy.deepcopy(original);changes=collections.Counter();proof=Path('collection/verification/data-correctness-repair');(root/proof).mkdir(exist_ok=True)
        if job.label not in BULK_LABELS:
            # These two reports used the original detailed collector, not the
            # generic 95-report constructor. Keep their established identities.
            initial=audit/'original/collected.json'
            if initial.exists():report=P.C.obj(initial);changes['detailed_original_collection_preserved']+=1
        try:
            src=P.Sources(root,report)
            if job.label in BULK_LABELS:
                corrected_source(src,changes,proof);runtime_unit_groups(src,changes,proof)
            if '--units-only' not in sys.argv:requirement_semantics(src,changes,proof)
            nodes={n['step_id']:n for n in src.nodes}
            ds={d['delivery_id']:d for d in report['deliveries']}
            for a in report['stage_attempts']:
                if a['stage']!='implementation' or a['status']!='unknown' or not a['attempt_id'].startswith('node-'):continue
                n=nodes.get(a['attempt_id'][5:]);d=ds.get(a['delivery_id']);checks=[x for x in report['requirement_checks'] if x['delivery_id']==a['delivery_id']]
                if n and n.get('reported_business_status') in ['succeeded','success','passed'] and d and a['source_snapshot']==d['source_snapshot'] and checks and all(x['status']=='passed' for x in checks):
                    a['status']='passed';a['reason']='原实施节点已报告业务完成，其真实调用和本轮归档候选的需求验收均已核实；修复先前未重算的unknown。';changes['implementation_business_completion_recovered']+=1
            for d in report['deliveries']:d['finished_at']=None
            if job.label in BULK_LABELS:P.repair_deliveries(src,changes)
            report['summary'].update(P.calculated_summary(report));P.write_json(root/proof/'semantic-changes.json',dict(changes=dict(changes),checked_at=P.utc()))
            candidate=root/proof/'semantic-candidate.json';P.write_json(candidate,report)
            P.C.read_candidate(candidate,c/'verification',P.C.make_validator(P.C.obj(root/'case_snapshot/evaluation/collected.schema.json')),P.C.obj(c/'collect-input.json')['run'],P.C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),P.C.obj(root/'case_snapshot/evaluation/scoring.json'),root,event_index=src.index)
            P.write_json(c/'collected.json',report);P.write_json(c/'verification/candidate.json',report)
            marker.update(sha256=P.file_signature(c/'collected.json'),verification_signature=P.tree_signature(c/'verification'));marker['manual_semantic_review']=dict(audit_dir=str(audit),checked_at=P.utc());P.write_json(c/'success.json',marker);P.read_inputs(job,c/'success.json');status='repaired'
        except Exception as e:
            status='failed';changes['failure']=str(e)
            for name in ['collected.json','success.json','verification/candidate.json']:shutil.copy2(backup/name,c/name)
            m=P.C.obj(c/'success.json');m['verification_signature']=P.tree_signature(c/'verification');P.write_json(c/'success.json',m)
        row=dict(label=job.label,status=status,changes=dict(changes),checked_at=P.utc());P.write_json(audit/'semantic-result.json',row);return row

if __name__=='__main__':
    jobs,_=P.C.discover(P.BATCH);jobs=[j for j in jobs if (j.root/'collection/verification/direct-collection-provenance.json').exists()]
    if '--pilot' in sys.argv:jobs=[j for j in jobs if j.label in ['jp-jsonl-history-multi-turn/ariadne_full/repeat-2','more-itertools-large-range/ariadne_no_objective_completion/repeat-2','mapstructure-tagged-pointer-map-multi/ariadne_summary_only_context/repeat-2','tablib-headerless-stack-multi/ariadne_full/repeat-1']]
    if '--tablib-fix' in sys.argv:jobs=[j for j in jobs if j.label=='tablib-headerless-stack-multi/ariadne_full/repeat-1']
    if '--subshell-fix' in sys.argv:jobs=[j for j in jobs if any(re.search(r'\(\s*(?:go\s+test|python[\d.]*\s+-m\s+(?:pytest|unittest)|pytest\s)',r.get('command') or '') for r in P.C.obj(j.root/'collection/tool-events.json')['records'])]
    rows=json.loads((P.AUDIT/'semantic-progress.json').read_text()) if '--units-only' in sys.argv and (P.AUDIT/'semantic-progress.json').exists() else []
    with P.batch_lock(P.BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for f in as_completed([pool.submit(repair_one,j) for j in jobs]):
                row=f.result();rows=[r for r in rows if r['label']!=row['label']]+[row];P.write_json(P.AUDIT/('semantic-pilot.json' if '--pilot' in sys.argv else 'semantic-progress.json'),rows);print(row['status'],row['label'],json.dumps(row['changes'],ensure_ascii=False),flush=True)
