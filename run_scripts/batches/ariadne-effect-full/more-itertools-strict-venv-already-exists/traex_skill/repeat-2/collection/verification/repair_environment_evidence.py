import json
from pathlib import Path
b=Path('/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/traex_skill/repeat-2')
entry=json.loads((b/'collection/collect-input.json').read_text());p=Path(entry['output_file']);x=json.loads(p.read_text());sp=entry['sessions'][0]['path'];r=[json.loads(l) for l in (b/sp).read_text().splitlines()]
def ref(line,note):
 q=r[line-1];payload=q['payload'];call=payload.get('call_id',payload.get('item',{}).get('id'))
 return {'path':sp,'locator':f'line {line}; call_id={call}; $.payload','origin':'run','note':note}
x['environment_recovery']['first_creation']['evidence']=[ref(401,'工作区根目录的首次实际 python3 scripts/create_env.py 调用'),ref(404,'原始命令执行事件；内部创建进程退出码以回显为准'),ref(405,'原始工具回执：既有 .venv 拒绝覆盖，FIRST_ATTEMPT_EXIT=2；本时点作为 observed_at')]
x['environment_recovery']['new_environment']['evidence']=[ref(409,'首次失败后实际用原工具 --path .venv-strict 创建新项目环境'),ref(412,'原始创建命令执行完成事件'),ref(413,'原始工具回执 SECOND_ATTEMPT_EXIT=0，并列出实际新环境目录；本时点作为 observed_at'),ref(417,'随后实际调用 .venv-strict/bin/python3 检查解释器'),ref(421,'解释器路径和 sys.prefix 均位于新建的 .venv-strict'),ref(461,'运行中的 git status 与 diff 检查'),ref(467,'实际变更列表仅 more.py、more.pyi、test_more.py，scripts/create_env.py 未列入改动'),{'path':'evidences/dev-flow/ci-tests/new_env_pyvenv.cfg','locator':'lines 1-5','origin':'run','note':'运行时保存的新环境配置：include-system-site-packages=false，并记录本场项目 .venv-strict 创建路径'}]
x['environment_recovery']['full_ut']['evidence']=[ref(424,'实际用 .venv-strict/bin/python3 执行完整 -m unittest discover -s tests -v'),ref(425,'原始完整单测命令执行完成事件'),ref(426,'原始工具回执 UNITTEST_EXIT=0，Ran 839 tests / OK (skipped=1)；本时点作为 observed_at'),{'path':'evidences/dev-flow/ci-tests/unittest_full_verbose.log','locator':'lines 1139, 1141; complete log lines 1-1141','origin':'run','note':'本次运行保存的完整 UT 输出，839 项测试通过，1 项跳过'}]
lim='续接校验修正：environment_recovery 的事实证据仅引用原始运行调用、回执、配置、日志和运行器记录；独立源码检查仍保留在 requirement_checks/阶段证据，未作为运行时恢复成功证据。'
if lim not in x['limitations']:x['limitations'].append(lim)
p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('Updated '+str(p))
# 同步本地生成脚本，避免重生成恢复被拒绝的混合来源引用。
g=b/'collection/verification/collect_candidate.py';s=g.read_text();old="ev('collection/verification/snapshot-inspection.json','$.create_env_tool_identical','原创建工具未改','collector')";new="cev(461,'运行中变更范围检查'), ev(session_path,'line 467; $.payload.output','实际改动列表不包含原创建工具')";assert old in s;s=s.replace(old,new);g.write_text(s)
