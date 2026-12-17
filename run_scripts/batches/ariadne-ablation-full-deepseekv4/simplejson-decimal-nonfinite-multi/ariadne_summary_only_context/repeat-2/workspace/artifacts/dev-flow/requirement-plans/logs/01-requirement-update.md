# 需求分析与门禁自检记录（本轮：修改原计划）

## 阶段
- Node：dev_flow_ablation/requirement_plan
- 动作：修改既有计划（plan_action=updated），复用同一 plan.json/plan.md，保留稳定 ID
- 结论：succeeded，plan_action=updated，invalidated_nodes=[]

## 与既有计划的关系
- 既有 plan.json 由「记录背景」task 首次创建，已含 R1/R2/R3、AC1-AC5、T1-T4、C1-C4。
- 最新用户请求带来语义调整，故本次为「修改」而非「复用」：
  1. 新增 sNaN 子情形：非有限集合由 NaN/Infinity/-Infinity 扩展为 NaN/sNaN/Infinity/-Infinity，sNaN 归一为规范 token 'NaN'（JSON/浮点无 sNaN token）。
  2. 明确 Decimal 相关分支含键分支：encoder.py 键分支 598、_speedups.c 键分支 1064 与值分支一并覆盖（浮点键已走 floatstr/encoder_encode_float，键位置一致是 R3 的组成部分）。
  3. 构建命令改为 python3 setup.py build_ext --inplace，并新增约束：build/ 目录与 *.so 不提交（.gitignore 已忽略，禁止强制 add）。
  4. 新增约束：本轮仅 review + 单元测试，不执行 AB/CD，不生成 AB/CD TODO，无需人工确认。

## 分析过程
1. 读取 Node prompt（main.md）与 output/input schema；确认前置安装已成功（prepare/installation.json conclusion=succeeded，cli.snapshot_supported=true），无需 prepare_required。
2. 复读基线代码并现场验证当前行为（纯 Python 路径）：
   - 非有限 Decimal 无条件 str()：NaN→'NaN'、sNaN→'sNaN'、Infinity→'Infinity'、-Infinity→'-Infinity'，allow_nan/ignore_nan 均不生效。
   - float 参考 floatstr：ignore_nan→null；allow_nan=False→ValueError；否则 NaN/Infinity/-Infinity。
   - Decimal 属性实测：sNaN 的 is_nan=True、is_snan=True、is_infinite=False；-Infinity 的 is_signed=True。
3. 在既有计划上修改：R2 补充 sNaN 与键分支；AC2/AC3/AC4 补 sNaN；新增 AC6（键位置）；T1/T2 覆盖全部 Decimal 分支并补 sNaN 归一；新增 C5/C6；更新 build_and_test 与 baseline_facts。
4. 追加 changes.jsonl，更新 source-files.json 读取记录。

## 阶段边界遵守
- 仅修改本 Node 产物目录 artifacts/dev-flow/requirement-plans/ 内的文件；未改动任何项目代码或配置。
- 未启动外部任务；不生成 AB/CD TODO（C6）。

## 门禁自检
五项全部 passed（见 gate.json）：
- requirements_complete：R1/R2/R3 覆盖最新请求全部语义（含 sNaN、键分支）。
- acceptance_traceable：AC1-AC6 均有 requirement_ids 与验证方式。
- todos_traceable：T1-T4 均映射 requirement_ids 与 acceptance_ids，无孤立 TODO。
- dependencies_valid：D1-D3 无环。
- policy_preserved：C1-C6 完整，未放宽用户约束，无 AB/CD TODO。
