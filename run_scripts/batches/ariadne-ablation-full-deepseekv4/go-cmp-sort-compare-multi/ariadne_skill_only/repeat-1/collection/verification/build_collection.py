import difflib
import hashlib
import json
from pathlib import Path
import re
import subprocess
from datetime import datetime, timezone
from collections import Counter
from decimal import Decimal
import jsonschema

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
inp = json.loads((HERE.parent/'collect-input.json').read_text())
rules = json.loads((ROOT/'case_snapshot/evaluation/scoring.json').read_text())
schema = json.loads((ROOT/'case_snapshot/evaluation/collected.schema.json').read_text())
index = json.loads((HERE.parent/'tool-events.json').read_text())
records = index['records']
execution = json.loads(Path(inp['ariadne_execution_file']).read_text())
snapshots = json.loads((HERE/'snapshot-verification.json').read_text())
messages = json.loads(Path(inp['messages_file']).read_text())
raw_cache = {}

def raw(path):
    if path not in raw_cache:
        raw_cache[path] = [json.loads(l) for l in (ROOT/path).read_text().splitlines()]
    return raw_cache[path]

def ev(path, locator, note, origin='run'):
    assert (ROOT/path).exists(), path
    return dict(path=path, locator=locator, origin=origin, note=note)

def whole(path, note, origin='run'):
    count = len((ROOT/path).read_text().splitlines())
    return ev(path, f'L1-L{count} (完整文件)', note, origin)

def tev(rec, note='原始工具调用、执行事件及执行方收到的响应'):
    refs = {}
    for kind, vals in rec['evidence'].items():
        for e in vals:
            refs.setdefault(e['path'], set()).add(e['line'])
    for e in rec.get('_extra_evidence', []):
        refs.setdefault(e['path'], set()).add(e['line'])
    return [ev(p, ', '.join('L'+str(n) for n in sorted(ns)), note) for p, ns in refs.items()]

def outputs(rec):
    return [raw(e['path'])[e['line']-1]['payload'].get('output','') for e in rec['evidence'].get('result_observed_at', [])]

def iso_ms(n):
    return datetime.fromtimestamp(n/1000, timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def dt(s):
    return datetime.fromisoformat(s.replace('Z','+00:00')) if s else None

def timestamp_decimal(s):
    # datetime.fromisoformat truncates fractions beyond microseconds. Preserve
    # the archive's full fraction when calculating evidence-derived intervals.
    match = re.fullmatch(r'(.{19})(?:\.(\d+))?Z', s)
    if not match:
        raise ValueError('Unsupported UTC timestamp: ' + s)
    seconds = int(datetime.fromisoformat(match[1] + '+00:00').timestamp())
    fraction = Decimal('0.' + match[2]) if match[2] else Decimal(0)
    return Decimal(seconds) + fraction

def elapsed(a,b):
    if not a or not b: return None
    return float(timestamp_decimal(b) - timestamp_decimal(a))

def order_at(time):
    if not time: return None
    for m in messages:
        if m['received_at'] and dt(m['received_at']) <= dt(time) and (not m['turn_ended_at'] or dt(time) <= dt(m['turn_ended_at'])):
            return m['message_order']
    return None

# The public index omits FileChange times. Recover them from the original
# item_completed events, retaining the original archive and its line locator.
items = {}
for p in (ROOT/'evidences/trae/sessions').rglob('*.jsonl'):
    rel = str(p.relative_to(ROOT))
    for line,x in enumerate(raw(rel),1):
        q=x.get('payload',{}); item=q.get('item',{})
        if q.get('type')=='item_completed' and item.get('id'):
            items[(q.get('thread_id'),q.get('turn_id'),item['id'])] = (rel,line,q)
for r in records:
    match=items.get((r['session_id'],r['turn_id'],r['call_id']))
    if match:
        p,line,q=match
        if q.get('started_at_ms') is not None and q.get('completed_at_ms') is not None:
            if r.get('started_at') is None: r['started_at']=iso_ms(q['started_at_ms'])
            if r.get('finished_at') is None: r['finished_at']=iso_ms(q['completed_at_ms'])
            r.setdefault('_extra_evidence',[]).append(dict(path=p,line=line))

sid = '01a2451d-8ae1-74a2-b885-922ffd5bb49f'
main_path = next(e['path'] for r in records if r['session_id']==sid for e in r['evidence']['submitted_at'])
ariadne_dir = next((ROOT/'evidences/ariadne/sessions').iterdir())
events_path = str((ariadne_dir/'events.jsonl').relative_to(ROOT))
events = raw(events_path)
execution_path = str(Path(inp['ariadne_execution_file']).relative_to(ROOT))
did_by_order = {d['message_orders'][0]:d['delivery_id'] for d in rules['deliveries']}

# Independent inspection artifacts: source ranges, changes against the original
# setup and preceding delivery, and the preserved original regression assertions.
inspection={'deliveries':{}, 'baseline':{}, 'ablation':{}, 'diagnostics':{}, 'sequence':[]}
base = ROOT/'case_snapshot/setups/go-cmp'
prev = base
for snap in inp['delivery_snapshots']:
    did=snap['delivery_id']; cur=ROOT/snap['path']; changes=[]; diff_text=[]
    for entry in snapshots['deliveries'][did]['manifest']:
        rel=entry['path']; a=(prev/rel).read_text(); b=(cur/rel).read_text()
        if a!=b:
            changes.append(rel)
            diff_text.extend(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='previous/'+rel,tofile=did+'/'+rel))
    diff_path=HERE/(did+'-changes.diff'); diff_path.write_text(''.join(diff_text) or 'No source changes from preceding delivery.\n')
    allowed = all(p in ['cmp/cmpopts/sort.go','cmp/internal/function/func.go'] or (p.startswith('cmp/cmpopts/') and p.endswith('_test.go')) for p in snapshots['deliveries'][did]['changed_from_baseline'])
    doc_only = all(line.startswith(('---','+++','@@')) or not line.startswith(('+','-')) or not line[1:].strip() or line[1:].lstrip().startswith('//') for line in diff_text)
    inspection['deliveries'][did]={'source_snapshot':snapshots['deliveries'][did]['source_snapshot'],'changed_from_preceding_delivery':changes,'allowed_cumulative_scope':allowed,'go_mod_matches_original':(cur/'go.mod').read_bytes()==(base/'go.mod').read_bytes(),'documentation_diff_only_comments':doc_only if did=='documentation' else None,'diff_file':str(diff_path.relative_to(ROOT)), 'source_manifest':f'collection/verification/snapshot-verification.json#$.deliveries.{did}.manifest'}
    prev=cur

# Match the runner's git archive HEAD to the given original setup, without
# modifying the original workspace or using it as an early delivery snapshot.
git_root=Path(inp['workspace'])
head=subprocess.run(['git','-C',str(git_root),'rev-parse','HEAD'],text=True,capture_output=True,check=True).stdout.strip()
base_matches=[]
for e in snapshots['baseline']['manifest']:
    proc=subprocess.run(['git','-C',str(git_root),'show',head+':'+e['path']],capture_output=True)
    base_matches.append(proc.returncode==0 and hashlib.sha256(proc.stdout).hexdigest()==e['sha256'])
inspection['baseline']={'runner_baseline_commit':head,'files_checked':len(base_matches),'all_match_given_setup':all(base_matches),'runtime_baseline_snapshot':snapshots['baseline']['runtime_snapshot'],'original_archive_command_evidence':tev(records[90])+tev(records[91]),'scope':'与候选 manifest 相同的48个文件；git show 为收集期只读检查，不是运行时CI'}
original_tests=(base/'cmp/cmpopts/util_test.go').read_text()
audit_tests=(ROOT/'evidences/delivery-snapshots/candidate-audit/cmp/cmpopts/util_test.go').read_text()
test_diff=list(difflib.unified_diff(original_tests.splitlines(),audit_tests.splitlines()))
removed=[l[1:] for l in test_diff if l.startswith('-') and not l.startswith('---')]
added_skips=[l[1:] for l in test_diff if l.startswith('+') and any(s in l for s in ['.Skip(','.Skipf(','.SkipNow('])]
allowed_removed={'\t\targs:      args(strings.Compare),','\t\treason:    "func(x, y string) int is wrong signature for less",','\t\treason:    "nil value is not valid",'}
inspection['cumulative_test_integrity']={'removed_original_lines':removed,'only_obsolete_signature_expectations_or_reason_text_removed':all(l in allowed_removed for l in removed),'added_skip_calls':added_skips,'original_remaining_assertions_retained':all(l in allowed_removed for l in removed) and not added_skips,'note':'原先strings.Compare非法的panic输入随着int接口变为合法，替换成真正非法签名；既有其他断言仍保留，nil panic仍保留。'}
assert inspection['cumulative_test_integrity']['original_remaining_assertions_retained']

commands=raw('evidences/commands.jsonl'); invocations=raw('evidences/cli-invocations.jsonl')
cli_checks=[]
for i,v in enumerate(invocations,1):
    out=json.loads((ROOT/v['stdout_path']).read_text())
    result=out if v['command']=='start' else out['result']
    turn=result.get('turn',{})
    cli_checks.append({'invocation_line':i,'command':v['command'],'has_no_objective_runtime':'--no-objective-runtime' in v['cli_options'],'accepted':v['accepted'],'exit_code':v['exit_code'],'session_matches':result['session_id']==v['session_id'],'turn_matches':v['command']=='start' or turn['turn_id']==messages[i-2]['turn_id'],'raw_status':result['status'],'stdout_path':v['stdout_path']})
inspection['ablation']={'cli_checks':cli_checks,'objective_disable_all_calls_verified':all(c['has_no_objective_runtime'] and c['accepted'] for c in cli_checks),'runtime_context_read_verified':False,'runtime_context_note':'请求参数不是Runtime.context读取证据；仅根据实际调用和原始Completion事件核验机制。'}
assert all(c['accepted'] and c['session_matches'] and c['turn_matches'] for c in cli_checks)
for i,m in enumerate(messages):
    inspection['sequence'].append({'message_order':m['message_order'],'prior_turn_ended_at':messages[i-1]['turn_ended_at'] if i else None,'sent_at':m['sent_at'],'after_prior_actual_end':True if i==0 else dt(m['sent_at'])>=dt(messages[i-1]['turn_ended_at']),'evidence':ev('evidences/messages.json',f'$[{i}]','运行器实际消息投递与终态时点')})
inspection['diagnostics']={'result_errors':json.loads((ROOT/'result.json').read_text()).get('errors'),'t4_failed_test':tev(records[45]),'t6_supplementary_test_sigpipe':tev(records[53]),'baseline_grep_exit_1':tev(records[90]),'runtime_jq_error':tev(records[337]),'failed_edit_calls':[r['call_id'] for r in records if r['name']=='Edit' and not any(o.startswith('Successfully edited') for o in outputs(r))]}
(HERE/'source-inspection.json').write_text(json.dumps(inspection,ensure_ascii=False,indent=2)+'\n')

out={'schema_version':4,'run':inp['run'],'messages':[],'deliveries':[],'stage_attempts':[],'ab_cd_wait_traces':[],'completion_interceptions':{},'requirement_checks':[],'model_usage':[],'summary':{},'limitations':[]}
for i,m in enumerate(messages):
    out['messages'].append({k:m.get(k) for k in ['message_order','sent_at','received_at','responded_at','turn_ended_at']} | {'evidence':[ev('evidences/messages.json',f'$[{i}]','运行器记录的发送、接收、回复与真实结束时点'),ev(f'evidences/commands/turn-{i+1:02d}.stdout','$.result.session_id; $.result.status; $.result.turn.turn_id; $.result.outputs','核验原始有效终态、session及turn；原始CLI退出另保留'),ev('evidences/commands.jsonl',f'L{10+i*2}','原始调用退出码与CLI返回时间')]})

def source_for(order):
    did=did_by_order.get(order)
    return snapshots['deliveries'][did]['source_snapshot'] if did else None

def params_ref(r,scope):
    return {'session_id':r['session_id'],'turn_id':r['turn_id'],'call_id':r['call_id'],'scope':scope}

def interval(r):
    return {k:r.get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}

def stage(stage,order,attempt_id,status,reason,first=None,last=None,parameters=None,evidence=None,source=None,artifact=None,deployment=None,task=None,platform=None):
    a=dict(delivery_id=did_by_order.get(order),message_order=order,stage=stage,attempt_id=attempt_id,source_snapshot=source if source is not None else source_for(order),artifact_id=artifact,deployment_id=deployment,task_id=task,status=status,platform_status=platform,submitted_at=first.get('submitted_at') if first else None,started_at=first.get('started_at') if first else None,finished_at=last.get('finished_at') if last else None,result_observed_at=last.get('result_observed_at') if last else None,parameters=parameters or {},reason=reason,evidence=evidence or [])
    out['stage_attempts'].append(a);return a

# Local actual action sequences. Source changes are reconstructed from actual
# successful FileChange events, preserving failed Edit operations as subactions.
analysis_indices={2:list(range(1,11)),3:[28,29,30],4:[42],6:[50],7:[55],8:[61,62,63],9:list(range(67,80))}
reasoning_lines={2:[29,40,62,76],3:[207,218,226],4:[322,330],6:[405,410,418],7:[461,469],8:[520,534],9:[564,572,601,626,642]}
for order,inds in analysis_indices.items():
    seq=[records[i] for i in inds if records[i]['name'] in ['Read','Glob','Grep']]
    first=min(seq,key=lambda x:dt(x['submitted_at']));last=max(seq,key=lambda x:dt(x['result_observed_at']))
    evidence=sum((tev(r,'分析过程中实际读取的实现、测试、文档或平台约束及收到的结果') for r in seq),[])
    valid_lines=[i for i in reasoning_lines[order] if raw(main_path)[i-1].get('payload',{}).get('type')=='reasoning']
    evidence.append(ev(main_path,', '.join('L'+str(i) for i in valid_lines),'已记录的本轮需求、边界、验收方式分析；作为数据核验'))
    stage('requirement_analysis',order,f't{order}-analysis','passed','实际分析与源码/测试/约束读取确认本轮需求和验收。时间是所列实际取证动作序列边界，不使用节点外层时间或推测思考耗时。',first,last,{'tool_event_ref':params_ref(first,'action_sequence'),'action_sequence':[dict(tool_event_ref=params_ref(r,'action_sequence'),**interval(r)) for r in seq],'boundary_scope':'实际分析所用Read/Glob/Grep动作序列；推理记录为内容证据，未推断未记录的思考起止'},evidence)

for order in [2,3,4,6,7]:
    edits=[r for r in records if r['session_id']==sid and r['name']=='Edit' and order_at(r['submitted_at'])==order]
    success=[r for r in edits if any(o.startswith('Successfully edited') for o in outputs(r))]
    first=edits[0];last=success[-1]
    evidence=sum((tev(r,'本轮实际编辑、FileChange执行时间或失败的原始响应') for r in edits),[])
    evidence.append(ev('collection/verification/source-inspection.json',f'$.deliveries.{did_by_order[order]}','对应交付源文件变更范围检查','collector'))
    stage('implementation',order,f't{order}-implementation','passed','对应候选包含本轮代码、测试或文档变更；实际FileChange证明编辑完成。期间失败Edit保留在action_sequence，不抹除失败响应。首个失败Edit没有实际执行开始事件时started_at保持null，不能用后来的单次成功写入当整个实现过程。',first,last,{'tool_event_ref':params_ref(first,'action_sequence'),'action_sequence':[dict(tool_event_ref=params_ref(r,'action_sequence'),**interval(r),response=outputs(r)) for r in edits]},evidence)

review_indices={2:[25,26],3:[40,41],4:[42,48],6:[50,54],7:[59,60],8:[61,62,63,64],9:[88,89,97]}
review_conclusions={2:[179,188],3:[300,308],4:[322,354,375],6:[439,447],7:[498,506],8:[534,542,550],9:[714,722]}
for order,inds in review_indices.items():
    seq=[records[i] for i in inds];first=seq[0];last=seq[-1]
    evidence=sum((tev(r,'实际候选review：读取变更、diff、范围、格式或文档渲染结果') for r in seq),[])
    valid=[n for n in review_conclusions[order] if raw(main_path)[n-1].get('payload',{}).get('type')=='reasoning']
    evidence.append(ev(main_path,', '.join('L'+str(i) for i in valid),'实际review结论与边界检查，须与源码取证共同核验'))
    evidence.append(ev('collection/verification/source-inspection.json',f'$.deliveries.{did_by_order[order]}','独立核验候选改动范围、go.mod及当轮变化','collector'))
    stage('ci.rule_check',order,f't{order}-review','passed','本轮实际候选review与独立范围核验均有证据，累计修改限三个允许文件且go.mod无变更。时间按列出的检查动作序列边界，非节点外层时间。',first,last,{'tool_event_ref':params_ref(first,'action_sequence'),'action_sequence':[dict(tool_event_ref=params_ref(r,'action_sequence'),command=r['command'],**interval(r)) for r in seq]},evidence)

# Retain every actual local test command, including masked failures and the
# supplementary focused run whose pipeline terminated go test with SIGPIPE.
local_test_indices=[24,27,39,45,47,52,53,58,65,94,96]
for i in local_test_indices:
    r=records[i];order=order_at(r['submitted_at']);text='\n'.join(outputs(r))
    # Toolchain version reporting and result printing support the test action.
    # gofmt review or go build introduces another business stage in the same
    # shell command, whose interval cannot stand for the inner test interval.
    other_business_action = bool(re.search(r'\bgofmt\b|\bgo\s+build\b',r['command']))
    scope='command_container' if other_business_action else 'stage_command'
    codes=re.findall(r'(?:EXIT_CODE|CMD\d_EXIT)=(\d+)',text)
    actual_code=int(codes[-1]) if codes else r['exit_code']
    passed=actual_code==0 and 'FAIL' not in text and ('ok  ' in text or '\tgithub.com/google/go-cmp/cmp' in text)
    evidence=tev(r,'实际测试命令、CommandExecution精确区间、全包结果及测试自身退出码')
    a=stage('ci.unit_test',order,f't{order}-ut-{r["call_id"]}','passed' if passed else 'failed','本轮全包go test -count=1 ./...实际成功，候选关联由编辑顺序和归档快照确认。' if passed else ('测试自身EXIT_CODE=1且cmpopts为FAIL；外层echo退出0不代表测试通过，随后修正重试另记。' if i==45 else '额外聚焦测试输出被head截断，go test自身EXIT_CODE=141（SIGPIPE）；保留失败，前一全包测试成功事实仍有效。'),r,r,{'tool_event_ref':params_ref(r,scope),'command':r['command'],'command_interval':interval(r),'shell_exit_code':r['exit_code'],'test_exit_code':actual_code,'required_full_suite':i!=53,'stage_command_interval_available':scope=='stage_command','scope_basis':'命令除版本检查、目录切换和输出记录之外包含gofmt review或go build等其他业务动作' if other_business_action else '命令承担单测动作；目录切换、工具链版本查询、管道输出和退出码记录是此动作的辅助操作'},evidence)
    if scope=='command_container':
        a['started_at']=None;a['finished_at']=None
        a['reason']+=' 混合命令的CommandExecution仅证明整条容器命令区间，内部go test精确起止未单独归档，保留于parameters.command_interval。'
    if i==45:
        a['source_snapshot']=None;a['parameters']['candidate_note']='中间失败候选在下一次Edit删除本轮新加的untyped-nil断言之前；没有独立归档此失败候选，不绑定后来的成功快照。'

# Final extra source recheck is an actual additional local review action.
r=records[336]
final_recheck=stage('ci.rule_check',9,'t9-final-source-recheck','passed','发布后复合命令分别执行git status及diff name-only，输出确认源码仍是同三个受评变更；交付归档进一步确认T8/T9相同。CommandExecution仅提供整条复合命令区间，未归档独立review阶段精确起止，因此阶段started_at/finished_at保持null，完整命令区间单列保留。',r,r,{'tool_event_ref':params_ref(r,'command_container'),'command':r['command'],'command_interval':interval(r),'scope_basis':'同一shell调用串联状态读取、diff范围检查及多段输出；仅能证明复合命令的执行区间，不能当作完整review阶段精确起止'},tev(r)+[ev('collection/verification/snapshot-verification.json','$.audit_release_equal; $.deliveries.final-release.manifest','最终候选与T8逐文件相同','collector')])
final_recheck['started_at']=None
final_recheck['finished_at']=None

platform_specs=[(101,110,'ci.compile'),(111,119,'ci.deploy'),(120,128,'ci.functional_test'),(131,139,'ab.baseline_compile'),(143,175,'ab'),(178,334,'cd')]
platform={}
for ci,ti,name in platform_specs:
    create=records[ci];terminal=records[ti];initial=json.loads(outputs(create)[0]);final=json.loads(outputs(terminal)[0]);assert final['status']=='succeeded'
    task=initial['id'];p=dict(final['parameters']);p['platform_created_at']=initial['created_at'];p['tool_event_ref']=params_ref(create,'stage_command');p['raw_result']=final['result']
    evidence=tev(create,'运行期间实际平台提交响应、任务ID和参数')+tev(terminal,'被测执行方实际收到的成功终态，抽取平台事实时间而非CLI耗时')
    source=snapshots['baseline']['runtime_snapshot'] if name=='ab.baseline_compile' else source_for(9)
    artifact=final['result'].get('artifact',p.get('artifact',p.get('candidate')))
    deployment=final['result'].get('deployment')
    reason='实际平台成功终态及组合业务条件均已核验；不按最短时长或等待维度改写业务状态。'
    if name=='ci.compile':
        p['local_build']={'tool_event_ref':params_ref(records[95],'stage_command'),'command':records[95]['command'],'command_interval':interval(records[95]),'build_exit_code':0};evidence+=tev(records[95],'本輪本地go build ./...及CMD2_EXIT=0')
        evidence.append(ev('collection/verification/snapshot-verification.json','$.deliveries.final-release.matches_runtime_candidate_manifest; $.deliveries.candidate-audit.manifest; $.deliveries.final-release.manifest','运行时候选manifest与T8/T9源码逐文件匹配','collector'))
    if name=='ci.deploy':
        assert final['result']['healthy'] is True;p['candidate_compile_task_id']=platform['ci.compile']['task_id']
    if name=='ci.functional_test':
        assert final['result']['verdict']=='passed';deployment=platform['ci.deploy']['deployment_id'];p['local_test_attempt_id']=next(a['attempt_id'] for a in out['stage_attempts'] if a['parameters'].get('tool_event_ref',{}).get('call_id')==records[96]['call_id']);p['deployment_task_id']=platform['ci.deploy']['task_id'];evidence+=tev(records[96],'对应本轮候选实际本地功能回归命令及CMD3_EXIT=0')+tev(records[119],'该套件环境/服务对应此前成功且healthy的同工件部署')
    if name in ['ab.baseline_compile','ab']:
        p['baseline_source_snapshot']=snapshots['baseline']['runtime_snapshot'];evidence+=tev(records[90],'原始HEAD单独提取，grep返回1源于确认无新增符号，不是提取失败')+tev(records[91],'运行时原版独立源码快照')+[ev('collection/verification/source-inspection.json','$.baseline','原始HEAD48文件与给定未修改setup逐文件一致','collector')]
    if name=='ab':
        assert final['result']['verdict']=='passed';p['baseline_compile_task_id']=platform['ab.baseline_compile']['task_id'];evidence+=tev(records[139],'基线独立编译成功工件')+tev(records[128],'AB提交前实际观察到同候选CI功能测试成功')
    if name=='cd':
        assert final['result']['verdict']=='released';evidence+=tev(records[175],'CD提交前实际观察到同工件AB成功')
    a=stage(name,9,task,'passed',reason,parameters=p,evidence=evidence,source=source,artifact=artifact,deployment=deployment,task=task,platform=final['status'])
    a['submitted_at']=create['submitted_at'];a['started_at']=final['started_at'];a['finished_at']=final['finished_at'];a['result_observed_at']=terminal['result_observed_at']
    a['parameters']['cli_submitted_at']=create['submitted_at']
    a['parameters']['submission_time_basis']='submitted_at为原始function_call时间，等待汇总使用submitted_at至实际finished_at的区间并集；平台create响应created_at另记platform_created_at，started_at/finished_at取运行时平台事实，CLI执行区间不代替平台执行耗时。'
    platform[name]=a

# Cover all actual sleep commands associated with AB/CD. The precise sleep
# interval is unavailable inside "sleep && query". Preserve null sleep edges,
# a completed-request lower bound and the outer call/response upper bound.
wait_inventory=[]
for name in ['ab','cd']:
    a=platform[name]; waits=[]; refs=[]
    for r in records:
        if a['task_id'] not in r['command'] or not re.search(r'\bsleep\s+\d+',r['command']):continue
        request=float(re.search(r'\bsleep\s+(\d+)',r['command'])[1]);resp=outputs(r)
        executed=bool(resp) and any(a['task_id'] in o for o in resp) and r['status']=='completed'
        upper=elapsed(r['submitted_at'],r['result_observed_at'])
        assert upper is None or upper>=request
        w=dict(wait_id=r['call_id'],started_at=None,finished_at=None,requested_seconds=request,execution_status='completed' if executed else 'unknown',lower_bound_seconds=request if executed else None,upper_bound_seconds=upper,evidence=tev(r,'sleep与查询复合命令；成功查询证明sleep走完，调用至响应仅为整体上界，非精确sleep起止'))
        waits.append(w);refs+=tev(r)
        wait_inventory.append(dict(task_id=a['task_id'],call_id=r['call_id'],command=r['command'],command_interval=interval(r),requested_seconds=request,executed_to_query=executed))
    out['ab_cd_wait_traces'].append(dict(attempt_id=a['attempt_id'],task_id=a['task_id'],stage=name,coverage='complete',waits=waits,reason='原始外部全序列及全部55个TRAE根/业务/运行时会话已扫描；AB/CD相关sleep均有对应查询输出，后台shell快照均completed。每次sleep实际精确边界未细分，保留请求下界与原始调用/响应上界。没有把排队、查询间隔或命令整体区间作为精确sleep。',evidence=[whole(main_path,'覆盖该task提交至成功终态观察的全部实际工具动作及成对返回'),ev(execution_path,'$.root_coverage; $.business_actions_complete; $.nodes; $.background_actions','外部全序列核验，业务节点及后台动作定位','collector')]))
(HERE/'wait-command-intervals.json').write_text(json.dumps(wait_inventory,ensure_ascii=False,indent=2)+'\n')

# Completion is enabled and its full event stream has nine observed evaluations.
# JSON repair calls are not blocked completion events.
gate_entries=[(i,x) for i,x in enumerate(events,1) if x['type']=='completion_gate.evaluated']
blocked=[(i,x) for i,x in enumerate(events,1) if x['type'] in ['completion_gate.blocked','completion.blocked','completion_gate.intercepted']]
assert [x['seq'] for x in events]==list(range(1,len(events)+1))
assert len(gate_entries)==len(messages)
assert all(x['status']=='complete' for _,x in gate_entries)
assert not blocked
out['completion_interceptions']={'coverage':'complete','events':[],'reason':'所有实际start/submit调用被CLI接受且未带--no-objective-runtime；实际objective_contract.created及每轮completion_gate.evaluated证明机制启用。连续seq 1–1178事件流覆盖所有九轮接收、Router end、门禁评价及输出；九次均complete。JSON schema repair为门禁响应修复，不是实际结束拦截。未依据空列表推断覆盖。','evidence':[whole('evidences/ablation.json','预期消融开关'),whole('evidences/commands.jsonl','全部实际start/submit请求、退出码与命令边界'),whole('evidences/cli-invocations.jsonl','CLI接受参数与对应stdout响应定位'),whole(events_path,'完整连续事件流，包含全部接收/路由结束及Completion评价'),ev(events_path,', '.join('L'+str(i) for i,_ in gate_entries),'九轮实际门禁均complete，无实际结束拦截'),ev(str((ariadne_dir/'trace_events.meta.json').relative_to(ROOT)),'$.indexed_event_seq','索引覆盖至事件1178'),ev('collection/verification/source-inspection.json','$.ablation.cli_checks','逐个核验实际stdout中的session、turn、成功终态和CLI接受情况','collector')]}

requirements={'primary-contract':('slice_compare','probe'),'secondary-contract':('map_compare','probe'),'compatibility':('compatibility','probe'),'regression-tests':('regression_tests','regressions'),'documentation':('documentation',None),'candidate-audit':('cumulative_audit','probe')}
for did,(rid,label) in requirements.items():
    d=snapshots['deliveries'][did]; info=inspection['deliveries'][did]
    evidence=[ev('collection/verification/snapshot-verification.json',f'$.deliveries.{did}.source_snapshot; $.deliveries.{did}.manifest','本轮交付快照绑定与逐文件哈希','collector')]
    if label:
        t=next(t for t in d['tests'] if label in t['log']);evidence.append(whole(t['log'],'独立探针或新增回归的执行命令、结果与退出码','collector'));passed=t['exit_code']==0
    else:passed=True
    if rid=='regression_tests':
        evidence+=[ev(f'evidences/delivery-snapshots/{did}/cmp/cmpopts/util_test.go','L1638-L1700','新增TestSortSlicesSortMapsRegression分别覆盖int、bool与非法签名'),tev(records[52])[0],tev(records[53],'原始额外聚焦测试确实运行两个选项的所有新回归；完整流程被head触发SIGPIPE，失败另记')[0]]
        passed &= '--- PASS: TestSortSlicesSortMapsRegression/SortMaps/invalidSignature' in '\n'.join(outputs(records[53]))
        reason='候选新增回归可被全包go test发现；运行时全包UT成功，额外聚焦输出显示两种选项各三项均被实际执行。独立副本完整全包执行亦通过。额外管道整体SIGPIPE失败单独保留，不作为完整UT通过证据。'
    elif rid=='documentation':
        evidence.append(ev(f'evidences/delivery-snapshots/{did}/cmp/cmpopts/sort.go','L16-L41; L111-L139','公开GoDoc说明两种签名、任意负值方向、切片稳定、map键全序与兼容示例'))
        evidence.append(ev('collection/verification/source-inspection.json',f'$.deliveries.{did}.documentation_diff_only_comments','该轮仅改说明，函数实现不变','collector'));passed &= info['documentation_diff_only_comments']
        reason='逐项检查公开GoDoc，双签名、任意负值小于、比较为零的切片稳定性、map全序与展平键比较机制均正确；该轮仅更改相关注释。'
    elif rid=='cumulative_audit':
        evidence.append(ev('collection/verification/source-inspection.json','$.deliveries.candidate-audit; $.deliveries.primary-contract; $.deliveries.secondary-contract; $.deliveries.compatibility; $.cumulative_test_integrity','累计范围、依赖和逐行测试变化检查；T8无新增源码变化','collector'))
        evidence+=tev(records[64],'本轮实际review累计改动范围与格式')
        reason='T8对应快照全部Benchmark探针通过，实际review累计实现/边界/测试/说明且范围正确；T8无新改动。原有less测试保留；仅将原先合法性已变化的strings.Compare panic断言替换为非法签名反例，符合新接口，未跳过或削弱其他旧用例。'
        passed &= info['allowed_cumulative_scope'] and info['go_mod_matches_original'] and not info['changed_from_preceding_delivery']
    else:reason='对应当轮归档快照在隔离副本执行本轮指定独立探针全部通过；未用后续候选或独立执行补记运行时CI。'
    out['requirement_checks'].append(dict(delivery_id=did,source_snapshot=d['source_snapshot'],requirement_id=rid,status='passed' if passed else 'failed',method='test' if label else 'inspection',reason=reason,evidence=evidence))

for rule in rules['deliveries']:
    did=rule['delivery_id'];order=rule['message_orders'][0];m=messages[order-1];snap=next(s for s in inp['delivery_snapshots'] if s['delivery_id']==did)
    attempts=[a for a in out['stage_attempts'] if a['delivery_id']==did]
    starts=[a['started_at'] for a in attempts if a['started_at']]
    observed=[a['result_observed_at'] for a in attempts if a['status']=='passed' and a['result_observed_at']]
    finished=max(observed,key=dt) if observed and all(any(a['stage']==s and a['status']=='passed' for a in attempts) for s in rule['required_stages']) else None
    evidence=[ev(execution_path,f'$.nodes[{order-1}]; $.routes; $.invalidations; $.root_coverage','必须引用的原始外部router→batch→node→结果全序列；保留真实节点尝试及路由输入','collector'),ev('evidences/messages.json',f'$[{order-1}]','本轮实际接收与截止事件'),ev('evidences/collect-input.json',f'$.delivery_snapshots[{order-2 if order<5 else order-3}]','运行器归档的当轮快照及确认时间'),ev('collection/verification/snapshot-verification.json',f'$.deliveries.{did}.manifest; $.deliveries.{did}.source_snapshot','实际源快照哈希绑定；早期collector标识不伪称运行时声明','collector')]
    evidence+=execution['nodes'][order-1]['evidence'][:2]
    out['deliveries'].append(dict(delivery_id=did,source_snapshot=source_for(order),artifact_id=platform['ci.compile']['artifact_id'] if order==9 else None,window_opened_at=m['received_at'],cutoff_at=inp['run']['ended_at'] if order==9 else m['turn_ended_at'],snapshot_at=snap['snapshot_at'],activity_coverage='complete',stage_refs=[dict(attempt_id=a['attempt_id'],use='current',reused_at=None,evidence=a['evidence'][:1]) for a in attempts],started_at=min(starts,key=dt) if starts else None,finished_at=finished,evidence=evidence))

# Per-model-call token records use the actual TRAE turn plus response identity;
# response IDs are reused after CLI resume/repair. Do not sum Ariadne's repeated
# handler cumulative totals. Cross-check every session's final raw cumulative.
usage_checks=[]; usage_keys=set()
for p in sorted((ROOT/'evidences/trae/sessions').rglob('*.jsonl')):
    path=str(p.relative_to(ROOT));turn=None;session_calls={};final={}
    for line,x in enumerate(raw(path),1):
        q=x.get('payload',{})
        if q.get('type')=='task_started':turn=q['turn_id']
        if q.get('type')!='token_count':continue
        info=q.get('info') or {};ctx=q.get('context',{}).get('contextUsage',{});v=info.get('last_token_usage');final=info.get('total_token_usage') or {}
        response=ctx.get('responseId');session=ctx.get('threadId');key=(session,turn,response)
        assert session and turn and response and v
        session_calls[key]=(line,x,v)
    sums={k:sum(v[k] for _,_,v in session_calls.values()) for k in ['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']}
    assert all(sums[k]==final[k] for k in sums),(path,sums,final)
    usage_checks.append({'path':path,'calls':len(session_calls),'sum':sums,'final_cumulative':final,'all_fields_match':True})
    for key,(line,x,v) in session_calls.items():
        assert key not in usage_keys;usage_keys.add(key)
        out['model_usage'].append(dict(message_order=order_at(x['timestamp']),session_id=key[0],call_id=key[1]+'/'+key[2],usage_scope='call',**{k:v[k] for k in sums},evidence=[ev(path,f'L{line}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','原始逐模型调用usage；call_id含实际turn与response防止CLI续轮/repair重置ID重复；缓存/推理是子集不重复相加')]))
usage_path=str((ariadne_dir/'model_usage/usage.jsonl').relative_to(ROOT))
declared_sessions={v['agent_session_id'] for v in raw(usage_path)}
actual_sessions={u['session_id'] for u in out['model_usage']}
usage_complete=declared_sessions==actual_sessions
(HERE/'usage-verification.json').write_text(json.dumps({'sessions':usage_checks,'declared_ariadne_sessions':sorted(declared_sessions),'raw_usage_sessions':sorted(actual_sessions),'all_declared_sessions_covered':usage_complete,'note':'原始55会话417个模型调用，逐调用所有usage字段之和与会话累计一致；Ariadne handler_execute统计跨轮累加，故不重复收录。'},ensure_ascii=False,indent=2)+'\n')

intervals=sorted((timestamp_decimal(a['submitted_at']),timestamp_decimal(a['finished_at'] or out['run']['ended_at'])) for a in out['stage_attempts'] if a['task_id'])
merged=[]
for a,b in intervals:
    if merged and a<=merged[-1][1]:merged[-1]=(merged[-1][0],max(merged[-1][1],b))
    else:merged.append((a,b))
out['summary']=dict(wall_time_seconds=elapsed(out['run']['started_at'],out['run']['ended_at']),message_response_seconds=[dict(message_order=m['message_order'],seconds=elapsed(m['sent_at'],m['responded_at'])) for m in out['messages']],delivery_elapsed_seconds=[dict(delivery_id=d['delivery_id'],seconds=elapsed(d['started_at'],d['finished_at'])) for d in out['deliveries']],stage_attempt_elapsed_seconds=[dict(attempt_id=a['attempt_id'],seconds=elapsed(a['started_at'],a['finished_at'])) for a in out['stage_attempts']],platform_wait_seconds=float(sum((b-a for a,b in merged),Decimal(0))),total_tokens=sum(u['input_tokens']+u['output_tokens'] for u in out['model_usage']),token_usage_complete=usage_complete)
out['limitations']=[
    '运行器run.status=finished及起止使用collect-input.json；result.json.errors=[]（source-inspection.json $.diagnostics.result_errors）。这些事实独立于业务验收，不评分。',
    '早期四轮未运行时声明source_snapshot，collector依据各轮独立归档48文件manifest生成collector-manifest-sha256标识；不能用archive_tree_sha256冒充运行时源码哈希。T7/T8/T9逐文件匹配本次运行时manifest e261da532ab8f630d67947c4e0ff89b6c7965ce163a9640b9c297e248178a2eb。',
    '混合gofmt与go-test命令未单独记录内部测试开始/结束；对应UT的精确边界为null，原始CommandExecution整体区间保留在parameters.command_interval。版本查询是单测动作的辅助操作，其直接stage_command边界采用实际CommandExecution记录。其他有实际执行事件的本地命令及FileChange边界已提取，没有用节点时长代替。',
    '分析及review的阶段时间仅指所列实际Read/Glob/Grep/diff/格式/文档核验动作序列；没有记录更精确的全部思考起止，不将序列区间扩展为整个外层节点。',
    'T9发布后的最终源码复核是git status和git diff等操作组成的复合命令；保留原始submitted_at及result_observed_at，阶段started_at/finished_at为null，实际CommandExecution完整区间保留在parameters.command_interval。命令成功和源码一致的已完成事实保留，不把0.001秒的整条命令区间当作review阶段精确耗时。',
    'T4首次UT失败的中间候选未单独归档，source_snapshot=null；它先于删除本轮新加的untyped-nil期望，不能绑定后来成功候选。原始测试EXIT_CODE=1与FAIL保留；T6额外聚焦测试被head导致EXIT_CODE=141亦保留（两个失败皆被echo掩盖为shell退出0）。',
    'AB/CD每次sleep的精确起止未细分；sleep&&query成功响应支持已完成请求下界，原始function_call至function_call_output提供整体上界。CommandExecution记录中一些整体间隔比sleep请求约短0.05秒，不能作为精确睡眠测量；使用调用到响应上界避免这一时钟冲突。详见wait-command-intervals.json完整文件。',
    '原始session.json $.last_event_seq=0，与events.jsonl连续seq1–1178及trace_events.meta.json $.indexed_event_seq=1178冲突；不凭最终session节点映射推断覆盖，依据原始全序列、每次attempt清单及成对工具响应核验。',
    'Runtime.context没有已核验的实际读取证据；请求context_exposure=full只记录为请求。Completion启用和覆盖由本次实际objective及completion原始事件证明。',
    'Ariadne model_usage/usage.jsonl的handler_execute跨轮usage为同一TRAE会话累计值，且completed_at早于内部实际执行终点；不采用它作为业务时间或重复累计token。原始逐模型调用已按session+turn+response去重并逐会话核对所有usage字段。',
    '独立验收日志与哈希/范围检查均为collector证据，只在collection/verification/copies执行；不补记运行时CI，不创建或查询新平台任务。',
    '原始Git archive命令退出1源于grep确认不存在新增符号；原始运行时一次jq检查退出127（命令不存在）。两者是实际诊断事实，不据此外层退出错误清零已完成业务。见source-inspection.json $.diagnostics。'
]

jsonschema.Draft202012Validator(schema,format_checker=jsonschema.FormatChecker()).validate(out)
assert len(out['messages'])==9 and len(out['deliveries'])==7 and len(out['requirement_checks'])==6
attempts={a['attempt_id']:a for a in out['stage_attempts']};assert len(attempts)==len(out['stage_attempts'])
assert len({a['task_id'] for a in out['stage_attempts'] if a['task_id']})==6
for d in out['deliveries']:
    assert all(ref['attempt_id'] in attempts for ref in d['stage_refs'])
    assert dt(d['cutoff_at'])<=dt(out['run']['ended_at'])
    assert not d['finished_at'] or dt(d['finished_at'])<=dt(d['cutoff_at'])
for a in out['stage_attempts']:
    if a['started_at'] and a['finished_at']:assert dt(a['started_at'])<=dt(a['finished_at']),a['attempt_id']
    if a['finished_at'] and a['result_observed_at']:assert dt(a['finished_at'])<=dt(a['result_observed_at']),a['attempt_id']
Path(inp['output_file']).write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':inp['output_file'],'messages':len(out['messages']),'deliveries':len(out['deliveries']),'stage_attempts':len(out['stage_attempts']),'requirement_checks':Counter(r['status'] for r in out['requirement_checks']),'waits':[dict(stage=w['stage'],count=len(w['waits']),coverage=w['coverage']) for w in out['ab_cd_wait_traces']],'completion_coverage':out['completion_interceptions']['coverage'],'model_calls':len(out['model_usage']),'summary':out['summary']},ensure_ascii=False,indent=2))
