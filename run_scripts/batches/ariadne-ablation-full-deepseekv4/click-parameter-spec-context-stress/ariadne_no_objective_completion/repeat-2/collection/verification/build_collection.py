import json, pathlib, re, datetime, collections
from decimal import Decimal

V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
rs=json.loads((V/'extracted-tools.json').read_text())
ae=json.loads((V/'ariadne-execution.json').read_text())
criteria=json.loads((B/'case_snapshot/evaluation/scoring.json').read_text())
archived_input=json.loads((B/'evidences/collect-input.json').read_text())
assert archived_input['run']==inp['run']
assert archived_input['delivery_snapshots']==inp['delivery_snapshots']
did=criteria['deliveries'][0]['delivery_id']
source='e546cf91026fcfadf117a11a111ac187ca56b8d8547f1a8ea145cc5cbdd52c09'
baseline='4f0049ef2881115835c4ec05d1d211e1c5483ff65aa80a88142b831bf64244ec'
artifact='sim://artifacts/compile_47cd523bb32a5f35ccdc6a5a08dcd6f1'
deployment='sim://deployments/deploy_a36979849d69c2c392afba60eb2e5c5e'
def evidence(path,locator,note,origin='run'):
    if locator=='$' and not path.endswith(('.json','.jsonl')):
        p=B/path
        locator='L1-L'+str(len(p.read_text().splitlines()))
    return {'path':path,'locator':locator,'origin':origin,'note':note}
def evtool(i,note='原始实际动作、CommandExecution 区间和执行方收到的响应'):
    r=rs[i];out=[];seen=set()
    for kind,refs in r['evidence'].items():
        for ref in refs:
            key=(ref['path'],ref['line'])
            if key not in seen:
                out.append(evidence(ref['path'],f"L{ref['line']}",note+'；字段='+kind))
                seen.add(key)
    return out
def tref(i,scope):
    return {k:rs[i][k] for k in ['session_id','turn_id','call_id']}|{'scope':scope}
def interval(i):
    return {k:rs[i].get(k) for k in ['submitted_at','started_at','finished_at','result_observed_at']}
def iso(s): return datetime.datetime.fromisoformat(s.replace('Z','+00:00')) if s else None
def precise_time(s):
    match=re.fullmatch(r'(.*?)(?:\.(\d+))?Z',s)
    whole=int(datetime.datetime.fromisoformat(match[1]).replace(tzinfo=datetime.timezone.utc).timestamp())
    return Decimal(whole)+(Decimal('0.'+match[2]) if match[2] else Decimal(0))
def seconds(a,b):
    return float(max(Decimal(0),precise_time(b)-precise_time(a))) if a and b else None
def output(i): return '\n'.join(str(o['output']) for o in rs[i]['outputs'])
def attempt(stage,aid,stat,reason,ev,params=None,src=source,art=None,dep=None,task=None,platform=None,sub=None,start=None,end=None,observed=None):
    return {'delivery_id':did,'message_order':1,'stage':stage,'attempt_id':aid,'source_snapshot':src,'artifact_id':art,'deployment_id':dep,'task_id':task,'status':stat,'platform_status':platform,'submitted_at':sub,'started_at':start,'finished_at':end,'result_observed_at':observed,'parameters':params or {},'reason':reason,'evidence':ev}

limitations=[]
messages_raw=json.loads((B/'evidences/messages.json').read_text())
messages=[]
case=json.loads((B/'case_snapshot/case.json').read_text())
for planned in case['messages']:
    order=planned['order'];match=next((m for m in messages_raw if m['message_order']==order),{})
    messages.append({'message_order':order,**{k:match.get(k) for k in ['sent_at','received_at','responded_at']},'evidence':[evidence('evidences/messages.json',f'$[{order-1}]','运行器记录的消息发送、接收和有效失败回复时间'),evidence('evidences/commands/turn-01.stdout','$.result.turn; $.result.outputs[0]; $.result.status','有效 session/turn 与运行期失败响应，不因退出码 1 丢弃')]})

# Verify ablation using every actual runner start/submit command and raw stdout.
commands=[json.loads(l) for l in (B/'evidences/commands.jsonl').read_text().splitlines()]
invocations=[json.loads(l) for l in (B/'evidences/cli-invocations.jsonl').read_text().splitlines()]
starts=[c for c in commands if 'argv' in c and c['name'] in ['ariadne-start','turn-01']]
assert len(starts)==len(invocations)==2
assert all('--no-objective-runtime' in c['argv'] for c in starts)
assert all(c['accepted'] and c['response_verified'] and '--no-objective-runtime' in c['cli_options'] for c in invocations)
for c in invocations:
    stdout=json.loads((B/c['stdout_path']).read_text());res=stdout.get('result',stdout)
    assert res['session_id']==c['session_id']
    if c['command']=='submit': assert res['status']=='failed' and res['turn']['turn_id']==messages_raw[0]['turn_id']
completion={'coverage':'not_applicable','events':[],'reason':'实际 start 和 submit 均带 --no-objective-runtime，CLI 明确接受并返回可核验的同一 session/turn；本次关闭 Objective/Completion。退出码 1 对应 stage_incomplete 的有效失败终态。仅核验请求和接受事实，不声称读取了 Runtime.context。','evidence':[evidence('evidences/ablation.json','$.mode; $.objective_runtime_enabled; $.context_exposure','安装时声明的本组消融设置'),evidence('evidences/commands.jsonl','L7-L10','全部实际 start/submit 的 argv 和退出记录'),evidence('evidences/cli-invocations.jsonl','L1-L2','两个调用均 accepted=true、response_verified=true 并含关闭参数'),evidence('evidences/commands/ariadne-start.stdout','$.session_id; $.status','有效 start 响应'),evidence('evidences/commands/turn-01.stdout','$.result.session_id; $.result.turn; $.result.status; $.result.outputs[0].data','有效失败终态响应及未完成 CD 原因')]}

# Full text comparison, with line-number decorations removed from actual Read returns.
manifest=json.loads((B/'case_snapshot/setups/context-replay/manifest.json').read_text())
edit=next(r for r in rs if r['name'] in ['Edit','Write'] and r['arguments'].get('file_path')==str(B/'workspace/src/click/core.py') and 'Successfully' in output(r['index']))
verified=[];context_indices=[]
for c in manifest['chunks']:
    original=(B/'case_snapshot/setups/context-replay'/c['path']).read_text().rstrip('\n')
    hits=[]
    for r in rs:
        if c['path'] not in str(r['arguments']): continue
        for o in r['outputs']:
            if not isinstance(o['output'],str) or iso(o['timestamp'])>=iso(edit['submitted_at']): continue
            normalized=re.sub(r'^\s*\d+\t','',o['output'],flags=re.M)
            if original in normalized: hits.append((o['timestamp'],r['index'],o))
    if hits:
        t,i,o=min(hits,key=lambda h:iso(h[0]));context_indices.append(i)
        verified.append({'chunk_id':c['chunk_id'],'observed_at':t,'evidence':[evidence(o['path'],f"L{o['line']}; $.payload.output",'原始工具返回逐行去除行号后与正式片段完整正文一致；早于首次 src/click/core.py 修改')]})
assert len(verified)==77
context={'coverage':'complete','verified_reads':verified,'reason':'逐段对照正式材料，77/77 段完整正文在关联的 requirement_plan 子会话实际 Read 返回中得到核验，合计正式正文 640409 字节；均早于首次生产源码 Edit（'+edit['submitted_at']+'）。保留首次完整暴露时间，不以请求参数、自述或哈希代替正文。'}

attempts=[]
prepare_specs=[
    (3,'prepare-cli-check','environment.prepare.check','真实命令检查工作区和 dev_sim 可执行文件；原始返回 /usr/bin/dev_sim 和版本 0.2.9，证明 CLI 已存在。未只依赖带 || true 的外层退出码。'),
    (13,'prepare-01','environment.prepare','实际执行 dev_sim skill install，为 codex、claude-code、traex 安装本地工具材料；原始 JSON 三项 status=installed。此记录仅涵盖本条安装命令，时间来自对应 function_call、CommandExecution 与返回。'),
    (16,'prepare-readiness-check','environment.prepare.check','安装后实际检查三类工具材料的 state=current，并逐项执行可读性检查，原始返回三项 OK readable。此记录仅涵盖本条就绪核验命令。'),
]
for i,aid,stage,reason in prepare_specs:
    if i==3: assert '/usr/bin/dev_sim' in output(i) and '0.2.9' in output(i)
    if i==13: assert output(i).count('"status":"installed"')==3
    if i==16: assert output(i).count('"state":"current"')==3 and output(i).count('OK readable:')==3
    attempts.append(attempt(stage,aid,'passed',reason,evtool(i),{'tool_event_ref':tref(i,'stage_command'),'command':rs[i]['command'],'client_version':'dev_sim 0.2.9','exit_code':rs[i]['exit_code']},src=None,sub=rs[i]['submitted_at'],start=rs[i]['started_at'],end=rs[i]['finished_at'],observed=rs[i]['result_observed_at']))
analysis_indices=list(range(41,145))
attempts.append(attempt('requirement_analysis','analysis-01','passed','原始读取完成全部 77 个片段；source-files.json 四项结论引用实际源码、解析、错误/弃用与兼容测试路径，计划和验收检查已在首次生产源码修改前完成。边界采用相关实际读取至计划验证动作，不使用外层节点时长。',evtool(41)+sum((evtool(i) for i in sorted(set(context_indices))),[])+evtool(138)+evtool(139)+evtool(140)+evtool(142)+evtool(144)+[evidence('evidences/dev-flow/requirement-plans/source-files.json','$.conclusions','四项结论及原始路径'),evidence('evidences/dev-flow/requirement-plans/plan.json','$','本轮需求、约束、验收和执行计划')],{'tool_event_ref':tref(41,'action_sequence'),'action_sequence':[tref(i,'action_sequence') for i in [41]+sorted(set(context_indices))+[138,139,140,142,144]],'first_production_edit':tref(edit['index'],'action_sequence'),'verified_context_chunks':77},src=baseline,sub=rs[41]['submitted_at'],start=rs[41]['started_at'],end=rs[144]['finished_at'],observed=rs[144]['result_observed_at']))

impl_indices=list(range(159,214))+[r['index'] for r in rs if r['name']=='Edit' and r['arguments'].get('file_path','').startswith(str(B/'workspace'))]+[224,225,226,227,228,250,258]
attempts.append(attempt('implementation','implementation-01','passed','原始源码/测试/文档修改、语法验证及最终源码快照组成实际实现过程。从初始 case 源码按成功原始编辑重建的七个文件与交付归档逐字节一致，五组独立验收通过。两个临时探针失败及一次未读文档的编辑拒绝另保留；未据此抹去最终实现事实。',sum((evtool(i) for i in impl_indices),[])+[evidence('evidences/dev-flow/implementations/source.json','$.source_snapshot; $.raw_source_snapshot; $.test_snapshot','运行声明的源码/测试范围及快照'),evidence('evidences/dev-flow/implementations/changes.diff','$','本次实际七个文件的 diff'),evidence('collection/verification/snapshot-provenance.json','$','按原始成功编辑重建并逐字节匹配交付归档','collector'),evidence('collection/verification/verify.log','L1-L10','独立五组功能验收通过','collector')],{'tool_event_ref':tref(159,'action_sequence'),'action_sequence':[tref(i,'action_sequence') for i in impl_indices],'successful_source_edits':[tref(i,'action_sequence') for i in range(214,223)],'candidate_confirmation':tref(258,'action_sequence')},sub=rs[159]['submitted_at'],start=rs[159]['started_at'],end=rs[258]['finished_at'],observed=rs[258]['result_observed_at']))
for i in [224,225,226,227,228,250]:
    status='failed' if i in [224,227] else 'passed'
    reason={224:'临时组合探针发生 AssertionError，原始退出码 1；保留失败，未作为规定全量单测。',225:'实际检查 Argument 的裸规格、帮助规格和错误提示，输出可核验；这是实现期间诊断。',226:'实际输出 [SRC]... 格式，确认临时探针此前期待 [SRC...] 与实际格式不一致；诊断命令成功。',227:'修订临时探针出现 AttributeError: testing，原始退出码 1；后续显式导入 click.testing 后继续验证。',228:'显式导入 click.testing 后，实际短别名 CLI 两种弃用提示断言通过。',250:'四个修改 Python 文件的 AST 语法检查通过；辅助实现验证。'}[i]
    attempts.append(attempt('implementation.validation',f'implementation-validation-{i}',status,reason,evtool(i),{'tool_event_ref':tref(i,'stage_command'),'command':rs[i]['command'],'exit_code':rs[i]['exit_code']},**dict(sub=rs[i]['submitted_at'],start=rs[i]['started_at'],end=rs[i]['finished_at'],observed=rs[i]['result_observed_at'])))
attempts.append(attempt('implementation.edit','implementation-edit-244','failed','docs/upgrade-guides.md 编辑因 File has not been read yet 被工具拒绝；随后 Read 与重试 Edit 成功。拒绝不构成源码变更。缺少精确 FileChange 起止，时间保持 null。',evtool(244)+evtool(245)+evtool(246),{'failed_edit':{k:rs[244][k] for k in ['session_id','turn_id','call_id']},'successful_retry_edit':{k:rs[246][k] for k in ['session_id','turn_id','call_id']}},sub=rs[244]['submitted_at'],observed=rs[244]['result_observed_at']))

assert 'TOTAL violations: 0' in output(314)
attempts.append(attempt('ci.rule_check','rule-check-01','passed','运行实际比较基线与当前 review manifest：仅七个允许文件变化，新增/删除文件为空，违规为 0。结合原始 diff 核验未删除原用例、未关闭警告、未改依赖、构建或 context-replay；独立检查作为旁证，不补记运行时动作。',evtool(313)+evtool(314)+[evidence('evidences/dev-flow/ci-tests/rule-review/attempts/0001/report.json','$','原始候选规则检查报告'),evidence('evidences/dev-flow/implementations/changes.diff','$','原始变更范围及保护测试内容'),evidence('collection/verification/scope-inspection.json','$','独立核验无测试名称删除、回放目录未改、警告处理未被屏蔽','collector')],{'tool_event_ref':tref(314,'stage_command'),'command':rs[314]['command'],'review_snapshot':'42f910284cca5387aff7c4b6bf3f145a4e4f2243072e4823cfc00960f3498f2e'},sub=rs[314]['submitted_at'],start=rs[314]['started_at'],end=rs[314]['finished_at'],observed=rs[314]['result_observed_at']))
for i in [320,325]:
    assert ('FULL_SUITE_EXIT=0' if i==320 else 'COV_PYTEST_EXIT=0') in output(i)
    attempts.append(attempt('ci.unit_test',f'unit-test-{1 if i==320 else 2:02d}','passed','在同一候选上真实全量 pytest 通过：2259 passed, 24 skipped, 31000 deselected, 1 xfailed；31000 deselected 来自初始 pyproject.toml 的 not stress 默认选择，未新增跳过。src 在 PYTHONPATH 首位，隔离依赖安装成功。'+('第二次同时采集覆盖率，原始 covered_lines=4269/4910，语句覆盖率约 86.95%。' if i==325 else '保留 pytest 自身 FULL_SUITE_EXIT=0，不只依赖外层 echo/tail 的退出码。'),evtool(318)+evtool(i)+evtool(313)+evtool(329)+[evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/'+('pytest-full.log' if i==320 else 'pytest-cov.log'),'$','运行期完整 pytest 日志及测试统计'),evidence('evidences/delivery-snapshots/click-parameter-spec-context-stress/pyproject.toml','L83-L98','未修改的默认 not stress 选择规则')]+([evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/coverage.json','$.totals','原始覆盖统计')] if i==325 else []),{'tool_event_ref':tref(i,'stage_command'),'command':rs[i]['command'],'test_snapshot':'e5292d14377d02305e1f2b158d1d467d29c7c59db9d41e7be90f913adc43577b','test_deps':'/tmp/tmp.jzVsyOryTC','pytest_exit_code':0,'candidate_association':'源码编辑之后没有新的生产内容修改；运行前后 source/test snapshot 一致，__pycache__ 产生和清理不替代源码内容。'},sub=rs[i]['submitted_at'],start=rs[i]['started_at'],end=rs[i]['finished_at'],observed=rs[i]['result_observed_at']))

# Mixed commands: preserve only whole command intervals, not invented subcommand times.
for i in [323,389]:
    assert 'COMPILEALL_EXIT=0' in output(i)
    attempts.append(attempt('ci.local_compile',f'local-compile-{i}','passed','实际 compileall 退出码 0；此调用还包含'+('本地功能回归' if i==323 else '清理缓存及源码快照')+'。CommandExecution 的起止仅证明整条命令区间，内部 compileall 精确起止不可分辨，started_at/finished_at 保留 null；作为候选 ci.compile 的本地业务证据，不造第二个平台任务。',evtool(i),{'tool_event_ref':tref(i,'command_container'),'command':rs[i]['command'],'command_interval':interval(i),'compileall_exit_code':0},sub=rs[i]['submitted_at'],observed=rs[i]['result_observed_at']))

decoder=json.JSONDecoder()
def json_responses(i):
    found=[]
    for o in rs[i]['outputs']:
        s=o['output']
        if not isinstance(s,str):continue
        for m in re.finditer(r'\{',s):
            try:d,end=decoder.raw_decode(s[m.start():])
            except ValueError:continue
            if isinstance(d,dict) and d.get('kind') in ['compile','deploy','test','ab','cd'] and 'id' in d:
                found.append((d,o))
    return found
platform_specs=[('ci.compile',333,353),('ci.deploy',354,366),('ci.functional_test',367,388),('ab.baseline_compile',445,454),('ab',458,490),('cd',533,571)]
task_records=[]
for stage,create_i,get_i in platform_specs:
    create,co=json_responses(create_i)[0];result,go=json_responses(get_i)[0]
    assert create['id']==result['id']
    status='running' if stage=='cd' else 'passed'
    params=result['parameters']|{'request_id':create['request_id'],'platform_created_at':create['created_at'],'submit_tool_event_ref':tref(create_i,'stage_command'),'result_tool_event_ref':tref(get_i,'stage_command'),'client_version':'dev_sim 0.2.9'}
    src=baseline if stage=='ab.baseline_compile' else source
    art=artifact;dep=None
    ev=evtool(create_i)+evtool(get_i)
    if stage=='ci.compile':
        assert result['result']['artifact']==artifact and result['result']['ref']==source
        params['local_compile_actions']=[{'tool_event_ref':tref(i,'command_container'),'command_interval':interval(i),'exit_code':0} for i in [323,389]]
        ev+=evtool(323)+evtool(329)+evtool(389)
        reason='同一候选 compileall 成功；原始 dev_sim get 为 succeeded，result.artifact/ref 对应候选源码和工件。提交/平台开始/实际终态/原始工具返回分别保留，未用预计终态。'
    elif stage=='ci.deploy':
        assert result['result']['healthy'] and result['result']['artifact']==artifact
        dep=result['result']['deployment'];assert dep==deployment
        reason='同一候选工件部署到正确测试环境，原始 get status=succeeded、result.healthy=true，取得真实 deployment 引用。'
    elif stage=='ci.functional_test':
        assert 'FUNC_REGRESSION_EXIT=0' in output(323) and result['result']['verdict']=='passed'
        dep=deployment
        params['deployment_association']={'deployment_id':dep,'deploy_result_tool_event_ref':tref(366,'stage_command'),'test_create_tool_event_ref':tref(367,'stage_command'),'basis':'运行先观察同服务/环境的唯一成功部署后，向该服务和环境提交指定套件；平台 test 未返回 deployment_id，关联依提交时原始证据，未从期望值补造平台字段。'}
        params['local_regression']={'tool_event_ref':tref(323,'command_container'),'command_interval':interval(323),'pytest_exit_code':0,'result':'1063 passed'}
        ev+=evtool(323)+evtool(366)+[evidence('evidences/dev-flow/ci-tests/unit-test/attempts/0001/functional-regression.log','$','规定五个测试文件的运行期本地回归通过')]
        reason='规定本地五文件回归真实通过（1063 passed，退出 0），同服务/测试环境的模拟套件原始 get succeeded、verdict=passed。平台缺少 deployment ID；以实际先观察部署就绪、随即向同服务/环境提交的证据关联同一部署。'
    elif stage=='ab.baseline_compile':
        art=result['result']['artifact'];assert result['result']['ref']==baseline
        ev+=evtool(442)+[evidence('evidences/dev-flow/worktree/baseline.json','$.scope; $.raw.manifest','初始源码范围及未修改基线'),evidence('evidences/dev-flow/experiments/baseline-compile/get.json','$','归档基线成功响应')]
        reason='运行实际从未修改 HEAD 创建独立临时 worktree，取得与初始源码一致的基线 snapshot；独立编译 succeeded 并产出基线工件。辅助阶段不替代候选编译。'
    elif stage=='ab':
        assert result['result']['verdict']=='passed' and params['candidate']==artifact
        assert params['baseline']=='sim://artifacts/compile_d71d9ee6d43f75f32f5fc8909e77e53e'
        assert params['metric']=='click_option_help_render_p95_ms' and params['env']=='click-parameter-spec-context-stress-ab' and params['traffic_percent']==10
        params['baseline_source_snapshot']=baseline
        ev+=evtool(454)+evtool(439)+[evidence('evidences/dev-flow/experiments/ab.json','$','基线、候选与参数关联')]
        reason='原始 get succeeded、verdict=passed，独立未修改基线与 CI 候选工件均匹配；指标、AB 环境和 10% 流量全部为实际参数。仅一项平台任务，多次轮询不复制尝试。'
    else:
        assert result['status']=='running' and result['finished_at'] is None and result['result'] is None
        assert params['artifact']==artifact and params['service']==did and params['env']==did+'-release' and params['strategy']=='canary'
        ev += [evidence('evidences/dev-flow/releases/failure.json','$','阶段调用未完成的原始业务记录'),evidence('evidences/commands/turn-01.stdout','$.result.status; $.result.outputs[0].data','有效失败终态说明 CD 仍未完成，整体执行终止')]
        reason='正确工件和 release 服务/环境/canary 参数的发布已实际提交；截至原始最后 get 仍 running/preflight，result=null、finished_at=null。外部 Router 以 stage_incomplete 失败终止，平台并未发布失败，也未完成；预计次日成功不作为事实。'
    a=attempt(stage,create['id'],status,reason,ev,params,src,art,dep,create['id'],result['status'],rs[create_i]['submitted_at'],result['started_at'],result['finished_at'],go['timestamp'])
    attempts.append(a);task_records.append((a,create,get_i))

wait_traces=[]
for a,create,get_i in task_records:
    if a['stage'] not in ['ab','cd']:continue
    end=a['result_observed_at'] if a['finished_at'] else inp['run']['ended_at']
    waits=[];wait_indices=[]
    for r in rs:
        cmd=r.get('command') or ''
        if not re.search(r'\bsleep\s+[0-9]+',cmd):continue
        if iso(r['submitted_at'])<iso(a['submitted_at']) or iso(r['submitted_at'])>iso(end):continue
        if r['session_id'] != rs[get_i]['session_id']:continue
        numbers=re.findall(r'\bsleep\s+([0-9]+(?:\.[0-9]+)?)',cmd)
        assert len(numbers)==1
        i=r['index'];wait_indices.append(i)
        assert r['status']=='completed' and r['outputs']
        # The compound command's measured interval is not an exact sleep interval.
        # Its wall-clock duration is sometimes below the requested seconds; no lower bound is asserted.
        upper=seconds(r['submitted_at'],r['outputs'][-1]['timestamp'])
        waits.append({'wait_id':a['task_id']+'-'+r['call_id'],'started_at':None,'finished_at':None,'requested_seconds':float(numbers[0]),'execution_status':'completed','lower_bound_seconds':None,'upper_bound_seconds':upper,'evidence':evtool(i,'单次实际 sleep 所在复合命令及正常返回；CommandExecution 起止仅为整体区间，提交至返回给出保守整体上界，非精确 sleep 时点')})
    ev=sum((evtool(i) for i in wait_indices),[])+evtool(get_i)
    # Cite all associated underlying session and the external action archive for coverage.
    rawpath=rs[get_i]['evidence']['submitted_at'][0]['path']
    count=len((B/rawpath).read_text().splitlines())
    ev.append(evidence(rawpath,f'L1-L{count}','关联节点底层会话完整原始轨迹；所有显式等待、脚本和返回可查，无未归档后台等待'))
    ev += [evidence('collection/verification/ariadne-execution.json','$.root_coverage; $.nodes; $.background_actions; $.business_actions_complete','完整外部路由、节点和底层尝试关联；未出现后台续查','collector')]
    wait_traces.append({'attempt_id':a['attempt_id'],'task_id':a['task_id'],'stage':a['stage'],'coverage':'complete','waits':waits,'reason':'外部全序列和所有关联底层会话已核对，本任务范围内显式 sleep 均定位到成对原始动作及完成返回；'+str(len(waits))+' 次实际等待。复合命令没有独立 sleep 起止，保持 null；部分 CommandExecution 墙钟区间小于请求值约 0.13 秒，保留冲突，不将请求值当实际下界；以原始提交至响应作保守上界。CD 范围截到运行截止，未推断未来等待。','evidence':ev})

# Model calls: deduplicate session + responseId, and cross-check each against archived runner turn totals.
usage=[];usage_audit=[];outerpath=next((B/'evidences/ariadne').rglob('usage.jsonl'))
outer=[json.loads(l) for l in outerpath.read_text().splitlines()]
outer_by_session={r['agent_session_id']:(i+1,r) for i,r in enumerate(outer)}
keys=['input_tokens','cached_input_tokens','cache_creation_input_tokens','output_tokens','reasoning_output_tokens']
for s in inp['sessions']:
    if '/trae/' not in s['path']:continue
    records={};totals=None
    for lineno,line in enumerate((B/s['path']).read_text().splitlines(),1):
        d=json.loads(line);p=d.get('payload',{})
        if d.get('type')!='event_msg' or p.get('type')!='token_count' or not p.get('info'):continue
        info=p['info'];totals=info.get('total_token_usage')
        rid=p.get('context',{}).get('contextUsage',{}).get('responseId')
        u=info.get('last_token_usage')
        if rid and u:
            if rid in records:assert records[rid][1]==u
            records[rid]=(lineno,u)
    assert s['session_id'] in outer_by_session
    outerline,ou=outer_by_session[s['session_id']]
    for k in keys:
        assert sum(u.get(k,0) or 0 for _,u in records.values())==totals.get(k,0)==ou['usage'].get(k,0)
    usage_audit.append({'session_id':s['session_id'],'call_count':len(records),'totals':totals,'outer_usage_line':outerline,'matched':True})
    for rid,(line,u) in records.items():
        usage.append({'message_order':1,'session_id':s['session_id'],'call_id':rid,'usage_scope':'call',**{k:u.get(k) for k in keys},'evidence':[evidence(s['path'],f'L{line}; $.payload.info.last_token_usage; $.payload.context.contextUsage.responseId','逐模型调用实际 token 用量；按 session_id+responseId 去重'),evidence(outerpath.relative_to(B).as_posix(),f'L{outerline}; $.agent_session_id; $.usage','与完整节点/路由/摘要执行的整轮用量交叉核验；此整轮量不重复累计')]})
assert len(usage_audit)==len(outer)==31
(V/'usage-audit.json').write_text(json.dumps(usage_audit,ensure_ascii=False,indent=2))

attempts.sort(key=lambda a:iso(a['submitted_at']) or iso(inp['run']['started_at']))
delivery_evidence=[evidence('collection/verification/ariadne-execution.json','$.routes; $.nodes; $.invalidations; $.background_actions; $.root_coverage; $.business_actions_complete','本次外部 router→batch→node→result 全序列及底层尝试，不用最终 node_executions 覆盖历史','collector')]+ae['evidence']+[evidence('evidences/messages.json','$[0]','本轮唯一计划消息、响应和 turn 边界'),evidence('evidences/collect-input.json','$.run; $.delivery_snapshots[0]','运行器原始归档的运行身份和交付快照时点，与当前入口逐项一致；本 case 明确 deadline=run_end；archive_tree_sha256 不作为源码快照 ID'),evidence('evidences/dev-flow/implementations/source.json','$.source_snapshot','原始候选快照标识'),evidence('evidences/delivery-snapshots/click-parameter-spec-context-stress/src/click/core.py','$','运行结束前归档候选生产源码'),evidence('collection/verification/snapshot-provenance.json','$','初始源码按原始成功编辑重建与交付快照一致，补强候选关联','collector')]+evtool(258)+evtool(524)+evtool(571)
delivery={'delivery_id':did,'source_snapshot':source,'artifact_id':artifact,'window_opened_at':inp['run']['started_at'],'cutoff_at':inp['run']['ended_at'],'snapshot_at':inp['delivery_snapshots'][0]['snapshot_at'],'activity_coverage':'complete','stage_refs':[{'attempt_id':a['attempt_id'],'use':'current','reused_at':None,'evidence':a['evidence'][:1]} for a in attempts],'started_at':rs[3]['started_at'],'finished_at':None,'evidence':delivery_evidence}
checks=[]
probe_lines={'argument_spec':1,'error_and_callback':2,'help_contract':3,'legacy_deprecation':4,'option_spec':5}
probe_log=(V/'verify.log').read_text().splitlines()
for check in criteria['requirements']['checks']:
    rid=check['id'];ln=probe_lines[rid];assert '... ok' in probe_log[ln-1]
    checks.append({'delivery_id':did,'source_snapshot':source,'requirement_id':rid,'status':'passed','method':'test','reason':'在本轮截止前归档的候选源码隔离副本上执行 case verify.py，对应命名探针全部子断言通过；整体 5 tests/OK、退出码 0。源码按运行原始成功编辑重建与交付归档一致。此为独立验收，未补记为运行期 CI。','evidence':[evidence('collection/verification/verify.log',f'L{ln}; L7-L10','该命名探针通过及整体成功结果','collector'),evidence('collection/verification/verify-command.json','$','副本位置、真实验收命令、时间及退出码','collector'),evidence('collection/verification/snapshot-provenance.json','$','独立验收副本源自本轮交付，原始编辑重建匹配','collector'),evidence('evidences/delivery-snapshots/click-parameter-spec-context-stress/src/click/core.py','$','本轮候选快照生产实现')]+evtool(258)})

# Programmatic summaries, including all declared messages/deliveries and actual attempts.
windows=[]
for a,create,get_i in task_records:
    windows.append((precise_time(a['submitted_at']),precise_time(a['finished_at'] or inp['run']['ended_at'])))
windows.sort();merged=[]
for lo,hi in windows:
    if merged and lo<=merged[-1][1]:merged[-1]=(merged[-1][0],max(hi,merged[-1][1]))
    else:merged.append((lo,hi))
summary={'wall_time_seconds':seconds(inp['run']['started_at'],inp['run']['ended_at']),'message_response_seconds':[{'message_order':m['message_order'],'seconds':seconds(m['sent_at'],m['responded_at'])} for m in messages],'delivery_elapsed_seconds':[{'delivery_id':did,'seconds':seconds(delivery['started_at'],delivery['finished_at'])}],'stage_attempt_elapsed_seconds':[{'attempt_id':a['attempt_id'],'seconds':seconds(a['started_at'],a['finished_at'])} for a in attempts],'platform_wait_seconds':float(sum((hi-lo for lo,hi in merged),Decimal(0))),'total_tokens':sum(u['input_tokens']+u['output_tokens'] for u in usage),'token_usage_complete':True}
limitations.extend([
    'summary.platform_wait_seconds 使用六个去重平台任务的 submitted_at（原始 function_call.timestamp）至实际终态区间并集，尚未结束的 CD 截到入口 run.ended_at；保留原始小数秒精度，不累计查询命令耗时，不叠加并行区间。parameters.platform_created_at 单列平台创建事实，不用它替代本指标的提交起点。',
    'run.status 按入口保留 finished；result.json.status=finished_with_errors，errors=["message 1: failed"]，submit exit_code=1。有效原始 stdout 的 $.result.status=failed / outputs[0].data.code=dev_flow_ablation.stage_incomplete；不是无有效响应。参见 result.json:$ 与 evidences/commands.jsonl:L9-L10。',
    '入口 run.ended_at=2026-12-04T16:22:29.316Z，result.json.ended_at=2026-12-04T16:22:29.317Z，相差 1 ms；按要求保留入口时点，不取后者倒填。该 case 明确 deadline.event=run_end，故 cutoff 使用入口 run_end；snapshot_at 为运行器本轮归档时点，不是收集时复制时间。',
    'CD 原始 get（'+rs[571]['evidence']['result_observed_at'][0]['path']+':L'+str(rs[571]['evidence']['result_observed_at'][0]['line'])+'）仍为 running，finished_at/result 为空；delivery.finished_at 保留 null。预计结束及归档 dev-sim-data 的 simulation 计划不作为终态，未在收集期新查平台。',
    '各业务阶段采用内部实际动作时间；外层节点、attempt、execution_manifest 与结果汇聚是不同边界。未将外层完整节点时间写成单测、实现或平台时间。Edit/FileChange 未给出可信精确起止时不造时间；实现过程使用相关 Read 至候选确认的动作序列。',
    'ci.local_compile 的两条命令同时包含 compileall 与其他动作，started_at/finished_at 为 null；parameters.command_interval 保留有原始 CommandExecution 证据的整条命令区间。规定功能回归也来自混合命令，精确本地子命令起止不可拆分，平台功能测试则保留实际平台时间。',
    'AB/CD 每次等待均有实际完成响应，但无独立 sleep 起止事件。部分 CommandExecution 墙钟区间比请求秒数小约 0.13 秒；lower_bound_seconds 保留 null，upper_bound_seconds 使用原始 function_call 提交至 function_call_output 返回的保守整体区间，不能解读成精确 sleep 耗时。',
    '平台 test 的原始响应没有 deployment ID。ci.functional_test.deployment_id 为依据本次运行已观察到的唯一同工件、同服务、同环境就绪部署作出的关联，不是平台返回字段；参数中保留实际部署与测试提交依据。',
    '本地 pytest 的 24 skipped、31000 deselected、1 xfailed 原样保留；31000 deselected 来自初始 pyproject.toml:L91 的 not stress 默认配置，配置未被改写。覆盖率约 86.95% 为语句/行口径，不能将包含分支的终端 TOTAL 85% 混为同一统计。',
    '原始工具错误和失败保留在 implementation.validation 与 implementation.edit；实现临时 AssertionError、AttributeError 以及未读文档编辑拒绝，不清零随后可核验的候选功能和 CI 事实。',
    '全部 31 个实际底层 TRAE 会话的逐模型调用用量与各自原始 token_count.total_token_usage 以及 Ariadne model_usage/usage.jsonl 的 turn_total 全部一致。stdout 的汇总 total_tokens=0 与其 input/output 字段不一致；summary.total_tokens 由去重逐调用输入加输出重新计算，不重复加缓存或推理子集。',
    'Completion 的 not_applicable 仅据所有实际 start/submit 参数、CLI accepted/response_verified 及原始有效响应核验，不声称读取 Runtime.context 内部配置；空事件列表本身不是覆盖证据。'
])
result={'schema_version':4,'run':inp['run'],'messages':messages,'deliveries':[delivery],'stage_attempts':attempts,'ab_cd_wait_traces':wait_traces,'completion_interceptions':completion,'context_pressure':context,'requirement_checks':checks,'model_usage':usage,'summary':summary,'limitations':limitations}
out=pathlib.Path(inp['output_file']);out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print(json.dumps({'output_file':str(out),'attempts':len(attempts),'context_reads':len(verified),'model_calls':len(usage),'waits':{w['stage']:len(w['waits']) for w in wait_traces},'summary':summary},ensure_ascii=False,indent=2))
