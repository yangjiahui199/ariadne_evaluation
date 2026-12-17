# 需求分析与门禁自检记录（本轮：兼容性修复/保留——修改原计划）

## 阶段
- Node：dev_flow_ablation/requirement_plan
- 动作：修改既有计划（plan_action=updated），复用同一 plan.json/plan.md，保留稳定 ID
- 结论：succeeded，plan_action=updated，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]

## 与既有计划的关系
- 既有 plan.json 已含 R1/R2/R3、AC1-AC7、T1-T4、C1-C6、D1-D3，此前已成功通过门禁。
- 最新用户请求将目标重构为「兼容性修复/保留」，主体为有限 Decimal，语义有变，故为「修改」而非「复用」：
  1. R1 扩展：有限 Decimal 除保留精度外，明确保留「已有尾零格式」（输出等于 str(Decimal)，如 '1.0'→'1.0'、'10.00'→'10.00'、'0.000'→'0.000'、'1E+2'→'1E+2'）。
  2. 新增 R4：维持旧接口行为不变（公开 API、默认值 use_decimal=True/allow_nan=False、c_make_encoder/c_make_scanner 接线、C 编码器默认启用）。
  3. 新增 R5：普通 float 编码无特殊行为漂移（有限 repr、非有限 allow_nan/ignore_nan 均与基线一致）。
  4. 本轮验证口径收紧为「只做本地 review 与 python3 -m unittest discover -s simplejson/tests，不包含 AB/CD」；据此 AC5 的纯 Python 路径验证改为本地 review 覆盖（必要时 _toggle_speedups(False) 仅用于一致性验证），build_and_test 同步调整。
- 原非有限 Decimal 需求（R2）及其验收/TODO 保留——「不得把调整请求中的未提及内容当作删除」；未新增 AB/CD TODO（C6）。

## 分析过程
1. 读取 Node prompt（main.md）与 output/input schema；确认前置安装证据已存在且有效（prepare/installation.json conclusion=succeeded、cli.snapshot_supported=true），不重新现场检查。
2. 读取既有 plan.json/plan.md/gate.json/result.json/input.json/changes.jsonl/source-files.json，判定为「修改」而非「复用/首次创建」。
3. 复读当前代码与测试，并现场验证行为：
   - 纯 Python 与 C 双路径对有限 Decimal 均输出 str(Decimal)：'1.0'→'1.0'、'10.00'→'10.00'、'0.000'→'0.000'、'1.2300'→'1.2300'、'1E+2'→'1E+2'（尾零格式已保留，属需保持的既有正确行为）。
   - float 非有限值在默认 allow_nan=False 下抛 ValueError（floatstr/encoder_encode_float 语义未变）。
   - test_decimal.py 现状：NUMS 已含 '10.00'（有限尾零），并已有非有限 allow/ignore/deny/key/nested 测试。
4. 在既有计划上修改：R1 扩展、新增 R4/R5；AC1 补尾零、AC5 追溯范围扩展、新增 AC8/AC9/AC10；新增 T5/T6/T7 与 D4；更新 summary、baseline_facts（补 interface 与有限尾零事实）、build_and_test、title。
5. 追加 changes.jsonl；更新 input.json（保存新 task）与 source-files.json（补复读 test_decimal.py 与 output.schema.json）。

## 阶段边界遵守
- 仅修改本 Node 产物目录 artifacts/dev-flow/requirement-plans/ 内的文件；未改动任何项目代码或配置。
- 未启动外部任务；不生成 AB/CD TODO（C6）。

## 门禁自检
五项全部 passed（见 gate.json）：
- requirements_complete：R1（精度+尾零）、R2（非有限）、R3（双后端一致）、R4（旧接口不变）、R5（float 无漂移）覆盖最新请求全部语义。
- acceptance_traceable：AC1-AC10 均有 requirement_ids 与验证方式，无孤立验收。
- todos_traceable：T1-T7 均映射 requirement_ids 与 acceptance_ids，无孤立 TODO。
- dependencies_valid：D1-D4 无环。
- policy_preserved：C1-C6 完整，未放宽用户约束，无 AB/CD TODO。
