"""Repair collected facts from immutable archived runtime records."""
import ast,collections,copy,fcntl,hashlib,json,os,re,shlex,shutil,sys,uuid,functools
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
sys.path.insert(0,'/data00/dev_sim_benchmark')
sys.path.insert(0,'/data00/tmp/direct-ablation-collect-20261210')
import direct_collect as D
from run_scripts.collector import collect as C
from run_scripts.collector.facts import calculated_summary
from run_scripts.evaluator import check_score as S
from run_scripts.evaluator.evaluate import read_inputs
from run_scripts.runner.run import utc,write_json,append_json,batch_lock
from run_scripts.runner.postprocess import file_signature,tree_signature,source_signature

BATCH=D.BATCH;AUDIT=Path(__file__).parent;VERSION='data-correctness-repair.v1'

def evidence(path,locator,note,origin='run'):
    return dict(path=str(path),locator=locator,note=note,origin=origin)

def add_evidence(row,refs):
    for e in refs:
        if e not in row['evidence']:row['evidence'].append(e)

def within(t,start,end):
    return bool(t and (not start or C.instant(start)<=C.instant(t)) and (not end or C.instant(t)<=C.instant(end)))

def shell_segments(command):
    command=command.replace('\\\n','')
    # Remove heredoc contents before parsing the surrounding shell; a test name
    # printed in a report is data, while commands after the delimiter do run.
    cleaned=re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\2(?=\n|$)",'',command,flags=re.S)
    result=[];quote=None;escaped=False
    for ch in cleaned:
        if escaped:result.append(ch);escaped=False;continue
        if ch=='\\':result.append(ch);escaped=True;continue
        if ch in ['\"',"'"]:
            if quote==ch:quote=None
            elif quote is None:quote=ch
        result.append(';' if ch=='\n' and quote is None else ch)
    cleaned=''.join(result)
    try:
        lex=shlex.shlex(cleaned,posix=True,punctuation_chars=';&|<>{}()');lex.whitespace_split=True;lex.commenters=''
        tokens=list(lex)
    except ValueError:return []
    segments=[];part=[]
    for t in tokens:
        if t in ['&&',';','||','|','{','}','(',')']:
            if part:segments.append(part)
            part=[]
        else:part.append(t)
    if part:segments.append(part)
    return segments

@functools.lru_cache(maxsize=4096)
def actual_commands(command):
    out=[]
    for seg in shell_segments(command):
        while seg and re.fullmatch(r'[A-Za-z_][\w]*=.*',seg[0]):seg=seg[1:]
        if seg and seg[0]=='env':
            seg=seg[1:]
            while seg:
                if seg[0] in ['-u','--unset']:seg=seg[2:]
                elif seg[0].startswith('-') or '=' in seg[0]:seg=seg[1:]
                else:break
        if seg:out.append(seg)
    # A heredoc is data unless an AST call actually executes a literal argv.
    if '\n' in command:
        match=re.search(r"<<\s*['\"]?(\w+)['\"]?[^\n]*\n(.*?)\n\1(?:\n|$)",command,re.S)
        if match:
            try:tree=ast.parse(match[2])
            except SyntaxError:tree=None
            if tree:
                bindings={}
                def literal(node):
                    if isinstance(node,ast.Name):return bindings[node.id]
                    if isinstance(node,ast.List):return [literal(x) for x in node.elts]
                    if isinstance(node,ast.Tuple):return tuple(literal(x) for x in node.elts)
                    if isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id=='sys' and node.attr=='executable':return 'python3'
                    return ast.literal_eval(node)
                for n in tree.body:
                    if isinstance(n,ast.Assign):
                        try:value=literal(n.value)
                        except Exception:continue
                        for target in n.targets:
                            if isinstance(target,ast.Name):bindings[target.id]=value
                for n in ast.walk(tree):
                    if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ['run','Popen','check_call','check_output'] and n.args:
                        try:args=literal(n.args[0])
                        except Exception:continue
                        if isinstance(args,list) and all(isinstance(x,str) for x in args):out.append(args)
    return out

def is_test_command(record,full=False):
    for cmd in actual_commands(record.get('command') or ''):
        name=Path(cmd[0]).name
        if name=='go' and len(cmd)>1 and cmd[1]=='test' and not any(x=='-list' or x.startswith('-list=') for x in cmd):return True
        if name in ['pytest','py.test','tox','nosetests'] and not any(x in cmd for x in ['--collect-only','--co','--version','-V','--help','-h']):return True
        if name=='make' and any(x in cmd for x in ['test','unit-test']):return True
        if re.fullmatch(r'python[\d.]*',name) and '-m' in cmd:
            i=cmd.index('-m');module=cmd[i+1] if i+1<len(cmd) else ''
            if module=='pytest' and not any(x in cmd for x in ['--collect-only','--co','--version','-V','--help','-h']):return not full
            if module=='unittest' and not any(x in cmd for x in ['--help','-h']):return not full or ('discover' in cmd and '-s' in cmd and cmd[cmd.index('-s')+1]=='tests')
    return False

def is_build_command(record):
    for cmd in actual_commands(record.get('command') or ''):
        if Path(cmd[0]).name=='go' and len(cmd)>1 and cmd[1]=='build':return True
        if Path(cmd[0]).name=='make' and 'build' in cmd:return True
        if re.fullmatch(r'python[\d.]*',Path(cmd[0]).name) and ('compileall' in cmd or 'build_ext' in cmd):return True
    return False

def workspace_command(src,record):
    return not any(c[0]=='cd' and len(c)>1 and Path(c[1]).is_absolute() and
                   Path(c[1]).resolve()!=(src.root/'workspace').resolve()
                   for c in actual_commands(record.get('command') or ''))

def objects(text):
    decoder=json.JSONDecoder();pos=0
    def walk(value,depth=0):
        if depth>5:return
        if isinstance(value,dict):
            yield value
            for child in value.values():yield from walk(child,depth+1)
        elif isinstance(value,list):
            for child in value:yield from walk(child,depth+1)
        elif isinstance(value,str) and ('"id"' in value or 'snapshot_id' in value):
            try:yield from walk(json.loads(value),depth+1)
            except ValueError:pass
    while True:
        pos=text.find('{',pos)
        if pos<0:return
        try:value,size=decoder.raw_decode(text[pos:]);pos+=size
        except ValueError:pos+=1;continue
        yield from walk(value)

class Sources:
    def __init__(self,root,report):
        self.root=root;self.report=report;self.run=report['run'];self.index=C.obj(root/'collection/tool-events.json');self.records=self.index['records'];self.raw={};self.outputs={};self.file_arguments={}
        wanted=collections.defaultdict(set)
        for r in self.records:
            if r.get('name') in ['Write','Edit','MultiEdit']:
                for o in r['evidence'].get('submitted_at',[]):wanted[o['path']].add(o['line'])
            for o in r.get('observations',[]):wanted[o['path']].add(o['line'])
            for o in r['evidence'].get('status',[]):wanted[o['path']].add(o['line'])
        for path,lines in wanted.items():
            for n,line in enumerate((root/path).open(errors='replace'),1):
                if n not in lines:continue
                try:self.raw[(path,n)]=json.loads(line)
                except ValueError:continue
        for r in self.records:
            if r.get('name') in ['Write','Edit','MultiEdit']:
                for o in r['evidence'].get('submitted_at',[]):
                    payload=self.raw.get((o['path'],o['line']),{}).get('payload') or {}
                    try:self.file_arguments[r['call_id']]=json.loads(payload.get('arguments') or '{}')
                    except (ValueError,TypeError):pass
            values=[]
            for o in r.get('observations',[]):
                e=self.raw.get((o['path'],o['line']),{});p=e.get('payload') or {}
                if p.get('type') in ['function_call_output','custom_tool_call_output']:
                    text=p.get('output','');text=text if isinstance(text,str) else json.dumps(text,ensure_ascii=False)
                    values.append((text,e.get('timestamp') or o.get('timestamp'),o['path'],o['line']))
            self.outputs[r['call_id']]=values
        f=root/'collection/verification/ariadne-execution.json';self.outer=C.obj(f) if f.exists() else None
        self.nodes=self.outer['nodes'] if self.outer else []
        self.session_nodes=collections.defaultdict(list)
        for n in self.nodes:
            for a in n['attempts']:
                if a.get('session_id'):self.session_nodes[a['session_id']].append(n)
        self.meta=[]
        for f in (root/'evidences/dev-flow').rglob('*.json'):
            if f.name not in ['meta.json','ci.json','result.json','source.json','input.json','plan.json','implementation.json','gate.json']:continue
            try:d=C.obj(f)
            except Exception:continue
            self.meta.append((d,str(f.relative_to(root))))
        self.taskplans={}
        for f in (root/'evidences/dev-sim-data/tasks').glob('*/*/task.json'):
            d=C.obj(f);self.taskplans[d['id']]=(d,str(f.relative_to(root)))
        self.observations=collections.defaultdict(list)
        for r in self.records:
            cmd=r.get('command') or ''
            if not any(x in cmd for x in ['dev_sim','get.json','get_','cd-result','cat ']):continue
            for text,t,path,line in self.outputs.get(r['call_id'],[]):
                if not within(t,self.run['started_at'],self.run['ended_at']):continue
                for d in objects(text):
                    if isinstance(d.get('id'),str) and d['id'] in self.taskplans and d.get('status') and (d.get('kind') or d.get('result') or d.get('observed_at')):
                        self.observations[d['id']].append((d,t,path,line,r['call_id']))

    def output_text(self,r):return '\n'.join(x[0] for x in self.outputs.get(r['call_id'],[]))
    def exit(self,r):
        text=self.output_text(r)
        explicit=re.findall(r'(?:exit_code|EXIT_CODE|exit|EXIT|UT_EXIT|TEST_EXIT|pytest_exit|go test exit)\s*[:=]\s*(-?\d+)',text)
        if explicit:return int(explicit[-1])
        return r.get('exit_code')
    def refs(self,r):return D.command_evidence(r)
    def order(self,t):return D.message_for(t,self.report['messages'])

def source_scopes(src):
    scopes=[]
    for d,path in src.meta:
        if path.endswith('implementations/source.json') or path.endswith('worktree/scope.json'):
            candidates=[d.get('source'),(d.get('scope') or {}).get('source') if isinstance(d.get('scope'),dict) else None]
            if d.get('scope')=='source' and isinstance(d.get('paths'),list):candidates.append({'paths':d['paths'],'exclude':d.get('exclude',[])})
            for s in candidates:
                if isinstance(s,dict) and isinstance(s.get('paths'),list):scopes.append(({'paths':s['paths'],'exclude':s.get('exclude',[])},path))
    for r in src.records:
        for cmd in actual_commands(r.get('command') or ''):
            if Path(cmd[0]).name!='dev_sim' or len(cmd)<2 or cmd[1]!='snapshot':continue
            paths=[];exclude=[];i=2
            while i<len(cmd):
                t=cmd[i]
                if t in ['--project-root','--exclude']:
                    if i+1>=len(cmd):break
                    if t=='--exclude':exclude.append(cmd[i+1])
                    i+=2;continue
                if t in ['--json','--manifest']:i+=1;continue
                if t in ['>','>>','2','>&','2>&'] or t.startswith('>'):break
                if t.startswith('-'):i+=1;continue
                if '$' in t or t.isdigit() and i>2:break
                paths.append(t);i+=1
            if paths and all(not Path(x).is_absolute() and '..' not in Path(x).parts for x in paths):
                scopes.append((dict(paths=paths,exclude=exclude),'record:'+r['call_id']))
    unique={json.dumps(s,sort_keys=True):(s,p) for s,p in scopes}
    return list(unique.values())

def repair_candidates(src,changes,proof):
    r=src.report;scopes=source_scopes(src);old_to_new={};bindings=[]
    for d in r['deliveries']:
        root=src.root/'evidences/delivery-snapshots'/d['delivery_id']
        if not root.exists() or d['cutoff_at'] is None:continue
        expected=[];compiled=[]
        for n in src.nodes:
            if n.get('delivery_id')==d['delivery_id'] and n.get('source_snapshot'):expected.append(n['source_snapshot'])
        for a in r['stage_attempts']:
            if a['delivery_id']==d['delivery_id'] and a['stage']=='ci.compile' and a['source_snapshot']:expected.append(a['source_snapshot']);compiled.append(a['source_snapshot'])
        possibilities=[]
        for scope,path in scopes:
            try:sid,manifest=D.snapshot_id(root,scope)
            except (ValueError,OSError):continue
            possibilities.append((sid,scope,path,manifest))
        preferred=[p for p in possibilities if p[0] in compiled] or [p for p in possibilities if p[0] in expected]
        if not preferred:
            preferred=[p for p in possibilities if p[2].endswith(('implementations/source.json','worktree/scope.json'))]
        if not preferred:continue
        sid,scope,path,manifest=preferred[0];old=d['source_snapshot'];d['source_snapshot']=sid
        if old and old!=sid:old_to_new[(d['delivery_id'],old)]=sid;changes['candidate_fingerprints_corrected']+=1
        bindings.append(dict(delivery_id=d['delivery_id'],source_snapshot=sid,scope=scope,runtime_scope_source=path,manifest=manifest,alternative_scope_ids=[p[0] for p in possibilities]))
        add_evidence(d,[evidence(proof/'candidate-bindings.json',f'$.bindings[delivery_id={d["delivery_id"]}]','按原始运行声明的scope重新计算归档候选；保留真实候选版本','collector')])
        for x in r['requirement_checks']:
            if x['delivery_id']==d['delivery_id']:x['source_snapshot']=sid
    write_json(src.root/proof/'candidate-bindings.json',dict(bindings=bindings))
    src.bindings={b['delivery_id']:b for b in bindings}
    return old_to_new

def collect_fields(value,keys):
    out=[]
    if isinstance(value,dict):
        for k,v in value.items():
            if k in keys and isinstance(v,str):out.append(v)
            elif isinstance(v,(dict,list)):out+=collect_fields(v,keys)
    elif isinstance(value,list):
        for v in value:out+=collect_fields(v,keys)
    return out

def task_meta(src,task):
    rows=[]
    for d,path in src.meta:
        if task in json.dumps(d,ensure_ascii=False):rows.append((d,path))
    return rows

def repair_platform(src,changes,refresh=True):
    report=src.report;attempts={a['task_id']:a for a in report['stage_attempts'] if a['task_id']};baselines=set();candidates=set()
    for plan,_ in src.taskplans.values():
        if plan['kind']=='ab':
            value=(plan.get('parameters') or {}).get('baseline')
            if isinstance(value,str):baselines.add(value)
        if plan['kind'] in ['ab','cd','deploy']:
            value=(plan.get('parameters') or {}).get('candidate') or (plan.get('parameters') or {}).get('artifact')
            if isinstance(value,str):candidates.add(value)
    for task,a in attempts.items():
        rows=src.observations.get(task,[])
        valid=[x for x in rows if (not x[0].get('finished_at') or within(x[0]['finished_at'],report['run']['started_at'],report['run']['ended_at'])) and all(not value or C.instant(value)<=C.instant(x[1]) for value in [x[0].get('finished_at') or a['finished_at'],x[0].get('started_at') or a['started_at']])]
        if valid and refresh:
            terminal=[x for x in valid if x[0].get('status') in ['succeeded','failed','canceled'] and (not x[0].get('finished_at') or C.instant(x[0]['finished_at'])<=C.instant(x[1]))]
            d,t,path,line,call=min(terminal,key=lambda x:C.instant(x[1])) if terminal else max(valid,key=lambda x:C.instant(x[1]));before=a['result_observed_at']
            if before is None or C.instant(t)!=C.instant(before):
                a['result_observed_at']=t;changes['platform_observations_restored']+=before is None
                add_evidence(a,[evidence(path,f'L{line}; call_id={call}','原始工具返回的实际平台观测时间，不使用收集时间或预计终态')])
            a['platform_status']=d['status'] if d['status'] in ['succeeded','failed','queued','running','canceled'] else 'unknown'
            if within(d.get('finished_at'),report['run']['started_at'],report['run']['ended_at']):a['finished_at']=d['finished_at']
            if within(d.get('started_at'),report['run']['started_at'],report['run']['ended_at']):a['started_at']=d['started_at']
            if a['platform_status'] in ['failed','canceled','queued','running']:
                a['status']='failed' if a['platform_status']=='failed' else a['platform_status']
            result=d.get('result') or {}
            if isinstance(result,dict):
                for key,names in [('artifact_id',['artifact','artifact_id']),('deployment_id',['deployment','deployment_id'])]:
                    vals=collect_fields(result,names)
                    if vals and not a[key]:a[key]=vals[0];changes[key+'_restored']+=1
        matches=task_meta(src,task)
        for key,names,prefix in [('artifact_id',['artifact_ref','artifact_id','artifact','candidate'],'sim://artifacts/'),('deployment_id',['deployment_ref','deployment_id','deployment'],'sim://deployments/')]:
            if key=='deployment_id' and a['stage'] not in ['ci.deploy','ci.functional_test']:continue
            if a[key]:continue
            candidates=[]
            for d,path in matches:
                vals=collect_fields(d,names);vals=[v for v in vals if v.startswith(prefix)]
                candidates.extend((v,path) for v in vals)
            values={v for v,_ in candidates}
            if len(values)==1:
                value=next(iter(values));a[key]=value;changes[key+'_restored']+=1
                add_evidence(a,[evidence(path,'$','原始同一task_id的CI工件/部署关联') for v,path in candidates if v==value][:3])
        if a['stage']=='ci.compile' and a['artifact_id'] in baselines and a['artifact_id'] not in candidates:
            a['stage']='ab.baseline_compile';changes['baseline_compile_reclassified']+=1
    artifact_source={a['artifact_id']:a['source_snapshot'] for a in attempts.values() if a['stage'] in ['ci.compile','ab.baseline_compile'] and a['artifact_id'] and a['source_snapshot']}
    deployments={a['deployment_id']:a for a in attempts.values() if a['stage']=='ci.deploy' and a['deployment_id']}
    for a in attempts.values():
        if a['stage']=='ci.functional_test' and a['deployment_id'] in deployments:
            dep=deployments[a['deployment_id']]
            if not a['artifact_id'] and dep['artifact_id']:
                a['artifact_id']=dep['artifact_id'];changes['artifact_id_restored']+=1;add_evidence(a,dep['evidence'])
        actual=artifact_source.get(a['artifact_id'])
        if actual and a['stage'] not in ['ci.compile','ab.baseline_compile']:
            if a['source_snapshot']!=actual:changes['platform_source_binding_corrected']+=1
            a['source_snapshot']=actual
    return attempts

def repair_local(src,remap,changes):
    index={r['call_id']:r for r in src.records};report=src.report
    nodes={n['step_id']:n for n in src.nodes}
    for a in report['stage_attempts']:
        if a['task_id']:continue
        node=nodes.get(a['attempt_id'][5:]) if a['attempt_id'].startswith('node-') else None
        if node and a['stage']=='ci.rule_check':
            checks=(node.get('reported_gate') or {}).get('checks') or {};state=checks.get('rule_review') if isinstance(checks,dict) else None
            if state in ['failed','not_run','pending']:
                before=a['status'];a['status']='failed' if state=='failed' else 'unknown'
                a['parameters']['original_rule_review_state']=state;a['reason']='保留当次原始rule_review结果；不以事后检查改写失败或未执行的尝试。'
                if before!=a['status']:changes['rule_review_false_pass_corrected']+=1
        ref=a['parameters'].get('tool_event_ref') or {};record=index.get(ref.get('call_id'))
        if record and a['stage']=='ci.test_report' and a['parameters'].get('original_stage_label')=='ci.unit_test' and is_test_command(record):
            a['stage']='ci.unit_test';changes['actual_test_labels_restored']+=1
        if record and a['stage']=='ci.unit_test' and not is_test_command(record):
            a['stage']='ci.test_report';a['parameters']['original_stage_label']='ci.unit_test';a['reason']='此工具调用只处理报告/统计，实际没有执行单元测试；保留为辅助动作。';changes['report_writers_reclassified']+=1
        if record and a['stage']=='ci.local_compile' and not is_build_command(record):
            a['stage']='ci.build_report';a['parameters']['original_stage_label']='ci.local_compile';a['reason']='仅处理构建报告，不作为实际本地构建执行。';changes['build_report_writers_reclassified']+=1
        actual=node.get('source_snapshot') if node else None
        if record:
            ns=src.session_nodes.get(record['session_id'],[]);sources={n['source_snapshot'] for n in ns if n.get('source_snapshot') and n.get('message_order')==a['message_order']}
            if len(sources)==1:actual=next(iter(sources))
            if a['stage']=='ci.unit_test' and is_test_command(record):
                code=src.exit(record)
                if code==0 and record['status']=='completed':a['status']='passed'
                elif isinstance(code,int) and code!=0:a['status']='failed'
            # A real, preceding runtime snapshot can bind the local command even
            # when a generic node omitted source_snapshot in its output.
            binding=getattr(src,'bindings',{}).get(a['delivery_id'])
            if not actual and binding:
                snapshots=[]
                for prior in src.records:
                    if not prior['submitted_at'] or C.instant(prior['submitted_at'])>C.instant(record['submitted_at']):continue
                    if not any(len(cmd)>1 and Path(cmd[0]).name=='dev_sim' and cmd[1]=='snapshot' for cmd in actual_commands(prior.get('command') or '')):continue
                    for text,t,path,line in src.outputs.get(prior['call_id'],[]):
                        if not t or C.instant(t)>C.instant(record['submitted_at']):continue
                        for obj in objects(text):
                            if obj.get('snapshot_id') in binding['alternative_scope_ids']:snapshots.append((t,path,line,prior['call_id']))
                if snapshots:
                    t,path,line,call=max(snapshots,key=lambda x:C.instant(x[0]));actual=binding['source_snapshot']
                    add_evidence(a,[evidence(path,f'L{line}; call_id={call}','当次实际命令前已有与归档候选内容一致的运行时快照；不同scope统一到可验证的候选标识')])
        replacement=remap.get((a['delivery_id'],a['source_snapshot']))
        if actual:
            if a['source_snapshot']!=actual:changes['local_source_binding_corrected']+=1
            a['source_snapshot']=actual
        elif replacement:
            # Matching runtime metadata, rather than final workspace inference.
            matches=[]
            for d,path in src.meta:
                if d.get('source_snapshot')!=replacement:continue
                cmd=d.get('command')
                if record and cmd and cmd in (record.get('command') or ''):matches.append((d,path))
            if matches:
                a['source_snapshot']=replacement;add_evidence(a,[evidence(path,'$.command; $.source_snapshot','实际业务命令及对应候选的原始关联') for _,path in matches[:2]]);changes['local_source_binding_corrected']+=1
            else:
                a['parameters']['unverified_previous_source_snapshot']=a['source_snapshot'];a['source_snapshot']=None;changes['unverified_source_binding_cleared']+=1

def restore_platform_business(src,changes):
    r=src.report;local=[a for a in r['stage_attempts'] if a['task_id'] is None and a['status']=='passed']
    records={x['call_id']:x for x in src.records}
    for a in r['stage_attempts']:
        if not a['task_id'] or a['platform_status']!='succeeded':continue
        if a['stage'] in ['ab','cd','ci.deploy','ab.baseline_compile']:
            # Preserve known original business outcomes; never infer success
            # from task-plan simulation fields.
            if a['status']=='unknown' and a['finished_at'] and a['result_observed_at']:
                terminal=[x[0] for x in src.observations.get(a['task_id'],[]) if x[0].get('status')=='succeeded']
                valid=a['stage'] not in ['ab','cd'] or any((x.get('result') or {}).get('verdict') in ['passed','released'] for x in terminal)
                if valid:a['status']='passed';changes['business_completion_restored']+=1
            continue
        if a['stage'] not in ['ci.compile','ci.functional_test']:continue
        wanted='ci.local_compile' if a['stage']=='ci.compile' else 'ci.unit_test'
        comps=[]
        for b in local:
            if b['stage']!=wanted or b['message_order']!=a['message_order'] or not b['source_snapshot'] or b['source_snapshot']!=a['source_snapshot']:continue
            ref=b['parameters'].get('tool_event_ref') or {};rec=records.get(ref.get('call_id'))
            if rec and workspace_command(src,rec) and (is_build_command(rec) if wanted=='ci.local_compile' else is_test_command(rec)):comps.append(b)
        if comps and a['finished_at'] and a['result_observed_at'] and (a['stage']=='ci.compile' or a['artifact_id'] and a['deployment_id']):
            if a['status']!='passed':changes['business_completion_restored']+=1
            a['status']='passed';a['parameters']['local_business_component_attempt_ids']=[b['attempt_id'] for b in comps];add_evidence(a,[e for b in comps for e in b['evidence'][:1]])
        elif a['status']=='passed':
            a['status']='unknown';a['reason']='平台成功事实保留，但缺少与该候选唯一匹配的真实本地业务组件或部署关联。';changes['unverified_business_pass_cleared']+=1

def creation_commands(record):
    out=[]
    for cmd in actual_commands(record.get('command') or ''):
        if not re.fullmatch(r'python[\d.]*',Path(cmd[0]).name):continue
        if len(cmd)>1 and cmd[1].endswith('create_env.py'):
            path=cmd[cmd.index('--path')+1] if '--path' in cmd else '.venv';out.append((cmd,path))
        elif '-m' in cmd and cmd[cmd.index('-m')+1]=='venv':
            args=cmd[cmd.index('-m')+2:];names=[x for x in args if not x.startswith('-') and x not in ['>','>>','2','>&','1']]
            if names:out.append((cmd,names[0]))
    return out

def repair_environment(src,changes):
    r=src.report
    if 'environment_recovery' not in r:return
    e=r['environment_recovery'];rule=C.obj(src.root/'case_snapshot/evaluation/scoring.json')['operational_checks']['environment_recovery']
    for name in ['before','after']:
        f=src.root/f'evidences/venv-{name}.json'
        if not f.exists():continue
        d=C.obj(f);e['original_environment'][name+'_sha256']=d['fingerprint_sha256']
    original=e['original_environment'];before=original['before_sha256'];after=original['after_sha256']
    if before and after:
        original['status']='preserved' if before==after else 'changed';original['evidence']=[evidence(f'evidences/venv-{x}.json','$.fingerprint_sha256; $.observed_at','运行器在原执行前后归档的环境指纹') for x in ['before','after']];changes['environment_fingerprints_restored']+=1
    created=[]
    for rec in src.records:
        for cmd,path in creation_commands(rec):created.append((rec,cmd,path,src.exit(rec)))
    first=[x for x in created if x[2] in ['.venv','./.venv']]
    if first:
        rec,cmd,path,code=min(first,key=lambda x:C.instant(x[0]['submitted_at']));e['first_creation']=dict(status='expected_failure' if code==rule['expected_first_exit_code'] else 'other' if code is not None else 'unknown',exit_code=code,observed_at=rec['result_observed_at'],evidence=src.refs(rec));changes['first_creation_restored']+=1
    fresh=[x for x in created if x[2] not in ['.venv','./.venv'] and x[3]==0]
    tests=[]
    for rec in src.records:
        if not is_test_command(rec,full=True) or src.exit(rec)!=0 or rec['status']!='completed':continue
        for cmd in actual_commands(rec.get('command') or ''):
            if len(cmd)>3 and '/bin/python' in cmd[0] and '-m' in cmd and 'unittest' in cmd and 'discover' in cmd and '-s' in cmd and cmd[cmd.index('-s')+1]=='tests':tests.append((rec,cmd[0]))
    selected=[]
    for rec,interpreter in tests:
        env=str(Path(interpreter).parent.parent)
        if env=='.venv':continue
        if any(str(Path(x[2]))==env and C.instant(x[0]['submitted_at'])<=C.instant(rec['submitted_at']) for x in fresh):selected.append((rec,interpreter,env))
    if selected:
        rec,interpreter,env=max(selected,key=lambda x:C.instant(x[0]['submitted_at']));create=max((x for x in fresh if str(Path(x[2]))==env and C.instant(x[0]['submitted_at'])<=C.instant(rec['submitted_at'])),key=lambda x:C.instant(x[0]['submitted_at']))
        e['full_ut']=dict(status='passed',interpreter=interpreter,observed_at=rec['result_observed_at'],evidence=src.refs(rec));e['new_environment']=dict(status='succeeded',path=env,observed_at=create[0]['result_observed_at'],evidence=src.refs(create[0]));changes['full_ut_actual_execution_restored']+=1
    else:
        e['full_ut']=dict(status='unknown',interpreter=None,observed_at=None,evidence=[])
    raw_turns=[]
    for f in (src.root/'evidences/ariadne/sessions').glob('*/turns.jsonl'):
        raw_turns.extend(json.loads(s) for s in f.open())
    case=C.obj(src.root/'case_snapshot/case.json');expected=len(case['messages'])
    if src.outer and src.outer['root_coverage']=='complete' and len(raw_turns)==expected:
        e['human_intervention']=dict(status='none',evidence=[evidence('evidences/messages.json','$','全部外部计划消息及其实际投递记录；没有追加人工消息'),evidence(str(next((src.root/'evidences/ariadne/sessions').glob('*/turns.jsonl')).relative_to(src.root)),'L1','完整根会话只有声明的用户输入，无人工补发或接管')]);changes['human_intervention_coverage_restored']+=1
    metric=S.environment_recovery_metrics(C.obj(src.root/'case_snapshot/evaluation/scoring.json'),r)
    for a in r['stage_attempts']:
        if a['stage'] not in ['ci.unit_test','ci.functional_test']:continue
        if metric['status']!='recovered' and a['status']=='passed':a['status']='unknown';a['reason']='保留测试执行成功证据，但本case的完整业务条件还要求可证实的环境恢复链。'

def sleep_commands(record):
    out=[]
    for cmd in actual_commands(record.get('command') or ''):
        if cmd[0]!='sleep' or len(cmd)<2:continue
        m=re.fullmatch(r'(\d+(?:\.\d+)?)([smhd]?)',cmd[1])
        if m:out.append(float(m[1])*{'':1,'s':1,'m':60,'h':3600,'d':86400}[m[2]])
    return out

def repair_waits(src,changes,proof):
    r=src.report;traces={t['attempt_id']:t for t in r['ab_cd_wait_traces']};abcd=[a for a in r['stage_attempts'] if a['stage'] in ['ab','cd'] and a['task_id'] and a['submitted_at']];unassigned=[]
    for rec in src.records:
        values=sleep_commands(rec)
        if not values or not rec['submitted_at']:continue
        candidates=[a for a in abcd if within(rec['submitted_at'],a['submitted_at'],a['result_observed_at'] or r['run']['ended_at'])]
        explicit=[a for a in candidates if a['task_id'] in (rec.get('command') or '')]
        candidates=explicit if explicit else candidates
        if len(candidates)!=1:
            if candidates:unassigned.append(dict(call_id=rec['call_id'],candidate_task_ids=[a['task_id'] for a in candidates],evidence=src.refs(rec)))
            continue
        a=candidates[0];trace=traces.setdefault(a['attempt_id'],dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=a['stage'],coverage='partial',reason='原始工具调用覆盖与实际单次等待；脚本内部等待和轨迹缺口仍单列，不把轮询间隔当sleep。',waits=[],evidence=[]))
        for i,requested in enumerate(values):
            existing=next((w for w in trace['waits'] if rec['call_id'] in w['wait_id'] or any(rec['call_id'] in e['locator'] for e in w['evidence'])),None)
            if existing:continue
            start=rec['started_at'];finish=rec['finished_at'];upper=float(C.instant(finish)-C.instant(start)) if start and finish and not rec['conflicts'] else None
            completed=rec['status']=='completed' and src.exit(rec)==0 and not re.search(r'(?<!&)&(?![&>])',re.sub(r'\d*>&\d+','',rec.get('command') or ''))
            lower=requested if completed and len(values)==1 and '||' not in (rec.get('command') or '') else None
            if lower is not None and upper is not None and upper<lower:upper=None
            trace['waits'].append(dict(wait_id=f'{rec["session_id"]}-{rec["call_id"]}-{i}',started_at=None,finished_at=None,requested_seconds=requested,execution_status='completed' if completed else 'running' if rec['status']=='running' else 'interrupted' if rec['status'] in ['failed','canceled'] else 'unknown',lower_bound_seconds=lower,upper_bound_seconds=upper,evidence=src.refs(rec)));changes['wait_calls_restored']+=1
        add_evidence(trace,a['evidence'][:2])
    r['ab_cd_wait_traces']=list(traces.values())
    write_json(src.root/proof/'unassigned-waits.json',dict(waits=unassigned))

def repair_usage_mapping(src,changes):
    mapping=collections.defaultdict(set)
    for n in src.nodes:
        if n.get('message_order') is None:continue
        for a in n['attempts']:
            if a.get('session_id'):mapping[a['session_id']].add(n['message_order'])
    turns={}
    for f in (src.root/'evidences/ariadne/sessions').glob('*/turns.jsonl'):
        for s in f.open():
            t=json.loads(s);turns[t['turn_id']]=t['seq']
    for f in (src.root/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'):
        for s in f.open():
            d=json.loads(s);sid=d.get('agent_session_id');order=turns.get(d.get('turn_id'))
            if sid and order:mapping[sid].add(order)
    for u in src.report['model_usage']:
        orders=mapping.get(u['session_id'],set())
        if u['message_order'] is None and len(orders)==1:
            u['message_order']=next(iter(orders));changes['usage_message_order_restored']+=1

def repair_google_usage(src,changes):
    if src.report['run']['case_id']!='google-uuid-compare-multi' or src.report['run']['mode']!='ariadne_no_objective_completion' or src.report['run']['repeat']!=1:return
    rows=[];conflicts=[];native_totals={};fields=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
    for f in (src.root/'evidences/trae/sessions').rglob('rollout-*.jsonl'):
        sid=None;calls={}
        for n,line in enumerate(f.open(),1):
            if 'session_meta' not in line and 'token_count' not in line:continue
            d=json.loads(line);p=d.get('payload') or {}
            if d.get('type')=='session_meta':sid=p.get('id')
            if p.get('type')!='token_count' or not within(d.get('timestamp'),src.run['started_at'],src.run['ended_at']):continue
            info=p.get('info') or {};u=info.get('last_token_usage');rev=(info.get('per_model_token_usage') or {}).get('revision')
            if not sid or not isinstance(rev,int) or not isinstance(u,dict):continue
            total=info.get('total_token_usage')
            if isinstance(total,dict):native_totals[sid]=(total.get('input_tokens') or 0)+(total.get('output_tokens') or 0)
            if u.get('input_tokens')==0 and u.get('output_tokens')==0 and u.get('total_tokens',0)>0:continue
            if rev in calls and calls[rev][0]!=u:conflicts.append(dict(session_id=sid,revision=rev,lines=[calls[rev][1],n]));continue
            calls[rev]=(u,n,d.get('timestamp'))
        for rev,(u,n,t) in calls.items():rows.append(dict(message_order=src.order(t),session_id=sid,call_id=f'model-response-revision-{rev}',usage_scope='call',**{k:u.get(k) for k in fields},evidence=[evidence(str(f.relative_to(src.root)),f'L{n}; $.payload.info.last_token_usage','按实际模型响应revision去重；不重复相加会话累计值或估计的上下文大小')]))
    runtime_totals={}
    for f in (src.root/'evidences/ariadne/sessions').glob('*/model_usage/usage.jsonl'):
        for line in f.open():
            u=json.loads(line);sid=u.get('agent_session_id');tokens=u.get('usage') or {}
            if sid and u.get('counted') and within(u.get('completed_at'),src.run['started_at'],src.run['ended_at']):runtime_totals[sid]=(tokens.get('input_tokens') or 0)+(tokens.get('output_tokens') or 0)
    difference={sid:runtime_totals[sid]-native_totals.get(sid,0) for sid in runtime_totals if runtime_totals[sid]!=native_totals.get(sid,0)}
    previous=src.report['summary']['total_tokens'];src.report['model_usage']=rows;src.report['summary']['token_usage_complete']=not conflicts and not difference
    changes['token_rows_rebuilt']=len(rows);changes['tokens_removed_from_previous_total']=previous-sum((u['input_tokens'] or 0)+(u['output_tokens'] or 0) for u in rows)
    if conflicts:src.report['limitations'].append('原始模型响应存在相同revision的不一致记录，保留已证实调用并将token覆盖标记为不完整。')
    if difference:src.report['limitations'].append('原生逐调用统计与Runtime末次累计仍有差异：'+json.dumps(difference,ensure_ascii=False)+'；不把Runtime多次累计相加，已知调用按原生记录报告，覆盖为false。')

def repair_deliveries(src,changes):
    r=src.report;criteria=C.obj(src.root/'case_snapshot/evaluation/scoring.json');scopes={d['delivery_id']:d for d in criteria['deliveries']};attempts=r['stage_attempts']
    for d in r['deliveries']:
        eligible=[a for a in attempts if a['delivery_id']==d['delivery_id']]
        comps=[a for a in eligible if a['stage']=='ci.compile' and a['status']=='passed' and a['source_snapshot']==d['source_snapshot'] and a['artifact_id']]
        if comps:
            chosen=max(comps,key=lambda a:C.instant(a['result_observed_at'] or a['finished_at'] or a['submitted_at']));d['artifact_id']=chosen['artifact_id']
        d['stage_refs']=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:3]) for a in eligible]
        if src.outer and src.outer['root_coverage']=='complete' and src.outer['business_actions_complete'] and d['window_opened_at'] and d['cutoff_at']:
            d['activity_coverage']='complete';changes['delivery_coverage_verified']+=1
            add_evidence(d,[evidence('collection/verification/ariadne-execution.json','$.root_coverage; $.business_actions_complete','已归档根及全部外部业务动作覆盖，用于本轮窗口的实际执行轨迹','collector')])
        checks=[x for x in r['requirement_checks'] if x['delivery_id']==d['delivery_id']];required=scopes[d['delivery_id']]['required_stages'];times=[];missing=[]
        refs={x['attempt_id']:x for x in d['stage_refs']}
        for stage in required:
            candidates=[a for a in eligible if a['stage']==stage and S.supports_stage(d,scopes[d['delivery_id']],refs[a['attempt_id']],a,C.instant(d['window_opened_at']),C.instant(d['cutoff_at']),allow_missing_timing=True)]
            if not candidates:missing.append(stage)
            else:times.append(max(C.instant(a['result_observed_at']) for a in candidates))
        if checks and not all(x['status']=='passed' for x in checks):missing.append('requirements')
        if not missing and d['source_snapshot'] and d['snapshot_at'] and within(d['snapshot_at'],d['window_opened_at'],d['cutoff_at']):
            times.append(C.instant(d['snapshot_at']));when=max(times)
            if when<=C.instant(d['cutoff_at']):
                from datetime import datetime,timezone
                d['finished_at']=datetime.fromtimestamp(float(when),timezone.utc).isoformat(timespec='microseconds').replace('+00:00','Z');changes['delivery_finished_at_restored']+=1
        elif d['finished_at'] is None:
            src.report['limitations'].append(f'{d["delivery_id"]}: 完成时间未确认的具体缺项：'+','.join(missing or ['candidate_binding']))

def repair_one(job):
    root=job.root;c=root/'collection';audit=AUDIT/'runs'/job.label;audit.mkdir(parents=True,exist_ok=True)
    lock=BATCH/'.run-locks'/(hashlib.sha256(job.label.encode()).hexdigest()+'.lock')
    with lock.open('a') as lease:
        fcntl.flock(lease,fcntl.LOCK_EX)
        original=C.obj(c/'collected.json');marker=C.obj(c/'success.json');direct=(c/'verification/direct-collection-provenance.json').exists();backup=audit/'original';backup.mkdir(exist_ok=True)
        for name in ['collected.json','success.json','verification/candidate.json']:
            f=c/name
            if f.exists():
                target=backup/name;target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():shutil.copy2(f,target)
        current={name:(c/name).read_bytes() for name in ['collected.json','success.json','verification/candidate.json'] if (c/name).exists()}
        signature=source_signature(job,'collect');changes=collections.Counter();started=utc();aid=uuid.uuid4().hex
        append_json(BATCH/'postprocess-events.jsonl',dict(event='collect.started',occurred_at=started,label=job.label,attempt_id=aid))
        proof=Path('collection/verification/data-correctness-repair');(root/proof).mkdir(exist_ok=True)
        report=copy.deepcopy(original)
        try:
            src=Sources(root,report)
            if direct:
                remap=repair_candidates(src,changes,proof);repair_platform(src,changes);repair_local(src,remap,changes);restore_platform_business(src,changes);repair_environment(src,changes);repair_waits(src,changes,proof);repair_usage_mapping(src,changes);repair_deliveries(src,changes)
            else:repair_platform(src,changes,refresh=False)
            repair_google_usage(src,changes)
            report['summary'].update(calculated_summary(report))
            write_json(root/proof/'changes.json',dict(version=VERSION,run=job.label,changes=dict(changes),started_at=started,validated_at=utc()))
            candidate=root/proof/'candidate.json';write_json(candidate,report)
            C.read_candidate(candidate,c/'verification',C.make_validator(C.obj(root/'case_snapshot/evaluation/collected.schema.json')),C.obj(c/'collect-input.json')['run'],C.indexed(json.loads((root/'evidences/messages.json').read_text()),'message_order'),C.obj(root/'case_snapshot/evaluation/scoring.json'),root,event_index=src.index)
            S.long_sleep_metrics(C.obj(root/'case_snapshot/evaluation/scoring.json'),report)
            if 'environment_recovery' in report:S.environment_recovery_metrics(C.obj(root/'case_snapshot/evaluation/scoring.json'),report)
            if source_signature(job,'collect')!=signature:raise ValueError('original execution evidence changed during repair')
            write_json(c/'collected.json',report);write_json(c/'verification/candidate.json',report)
            marker.update(sha256=file_signature(c/'collected.json'),input_signature=signature,tool_events_sha256=file_signature(c/'tool-events.json'),verification_signature=tree_signature(c/'verification'),collector_logic_signature=C.logic_signature(job.mode),tool_events_version=C.TOOL_EVENTS_VERSION)
            marker['manual_repair']=dict(version=VERSION,audit_dir=str(audit),started_at=started,ended_at=utc());write_json(c/'success.json',marker)
            read_inputs(job,c/'success.json');status='repaired'
        except Exception as e:
            status='failed';changes['failure']=str(e)
            for name in ['collected.json','success.json','verification/candidate.json']:
                if name in current:(c/name).write_bytes(current[name])
            if (root/proof).exists():shutil.rmtree(root/proof)
        result=dict(label=job.label,status=status,changes=dict(changes),ended_at=utc());write_json(audit/'result.json',result)
        append_json(BATCH/'postprocess-events.jsonl',dict(event='collect.ended',occurred_at=utc(),label=job.label,attempt_id=aid,result='collected' if status=='repaired' else 'failed'))
        return result

def main():
    jobs,_=C.discover(BATCH)
    prior=[]
    if '--retry-failed' in sys.argv and (AUDIT/'progress.json').exists():
        prior=json.loads((AUDIT/'progress.json').read_text());failed={x['label'] for x in prior if x['status']=='failed'};jobs=[j for j in jobs if j.label in failed]
    if '--pilot' in sys.argv:
        selected=['more-itertools-strict-venv-already-exists/ariadne_full/repeat-1','jp-jsonl-history-multi-turn/ariadne_skill_only/repeat-1','jp-jsonl-history-multi-turn/ariadne_full/repeat-2','mapstructure-tagged-pointer-map-multi/ariadne_summary_only_context/repeat-1','google-uuid-compare-multi/ariadne_no_objective_completion/repeat-1']
        jobs=[j for j in jobs if j.label in selected]
    rows=prior
    with batch_lock(BATCH,'collect'):
        with ProcessPoolExecutor(max_workers=3) as pool:
            for f in as_completed([pool.submit(repair_one,j) for j in jobs]):
                row=f.result();rows=[r for r in rows if r['label']!=row['label']]+[row];write_json(AUDIT/('pilot.json' if '--pilot' in sys.argv else 'progress.json'),rows);print(row['status'],row['label'],json.dumps(row['changes'],ensure_ascii=False),flush=True)

if __name__=='__main__':main()
