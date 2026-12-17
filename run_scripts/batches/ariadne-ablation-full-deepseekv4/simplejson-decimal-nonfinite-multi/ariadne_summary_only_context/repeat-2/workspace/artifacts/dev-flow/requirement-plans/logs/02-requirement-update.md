# 需求分析与门禁自检记录（本轮：继续修改原计划）

## 阶段
- Node：dev_flow_ablation/requirement_plan
- 动作：修改既有计划（plan_action=updated），复用同一 plan.json/plan.md，保留稳定 ID
- 结论：succeeded，plan_action=updated，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]

## 与既有计划的关系
- 既有 plan.json 已含 R1/R2/R3、AC1-AC6、T1-T4、C1-C6，且此前已成功通过门禁。
- 最新用户请求带来语义调整，故本次为「修改」而非「复用」：
  1. 参考方向明确：以纯 Python 编码器（encoder.py 的 decimalstr，复用 floatstr 语义）为非有限 Decimal 的处理规则参考，统一应用到默认启用的 C 加速编码路径（_speedups.c 的 encoder_encode_decimal，复用 encoder_encode_float 语义）。
  2. 新增「嵌套结构中的值」覆盖：非有限 Decimal 出现在 list/dict 内任意深度值位置时与顶层值同策略；据此新增 AC7，并更新 T1/T2/T3 的映射与动作（list 值/dict 值分支即嵌套结构中的值）。
  3. 测试主命令改为 python3 -m unittest discover -s simplejson/tests，并保存命令文本、退出码与结果摘要；纯 Python 路径以 _cibw_runner 或 _toggle_speedups(False) 补充验证（仅用于验证一致性，不构成生产代码强制回退）。
  4. 约束 C3 扩展：除「不得禁用 C 编码器」外，明确「不得强制回退到纯 Python」。

## 计划缺陷修正
1. simplejson 的 allow_nan 默认为 False（encoder.py __init__ 第 158 行 allow_nan=False），原 AC2/R2 中「默认 allow_nan=True」表述错误，改为「显式 allow_nan=True」，AC4 标注默认 False。
2. sNaN 不可哈希（实测 TypeError: Cannot hash a signaling NaN value），原 AC6 verify「分别对 NaN/sNaN/Infinity/-Infinity 键」错误；改为键位置仅覆盖 NaN/Infinity/-Infinity，sNaN 归一在值位置覆盖。

## 分析过程
1. 读取 Node prompt（main.md）与 output/input schema；确认前置安装证据已存在且有效（prepare/installation.json conclusion=succeeded、cli.snapshot_supported=true），不重新现场检查。
2. 读取既有 plan.json/plan.md/gate.json/result.json/input.json/changes.jsonl/source-files.json，判定为「修改」而非「复用/首次创建」。
3. 复读当前代码定位 Decimal 分支新行号：encoder.py 562/622/694/770（decimalstr 372）；_speedups.c 1066/3153（encoder_encode_decimal 2836）。
4. 实测确认：sNaN 不可哈希；allow_nan 默认 False；Decimal('sNaN').is_nan()=True、is_snan()=True。
5. 在既有计划上修改：R2/R3 补参考方向与嵌套结构；AC2/AC4/AC5/AC6 修正与补嵌套/测试命令；新增 AC7；T1/T2 更新行号并映射 AC7；T3 补嵌套结构与默认 allow_nan=False；T4 补 allow_nan 默认 False 说明；C3 扩展；更新 build_and_test、summary、baseline_facts。
6. 追加 changes.jsonl；更新 source-files.json；输出 invalidated_nodes=[implement, ci_test]（旧实现/CI 证据未覆盖 AC7 嵌套结构与最新测试命令口径，需重验）。

## 阶段边界遵守
- 仅修改本 Node 产物目录 artifacts/dev-flow/requirement-plans/ 内的文件；未改动任何项目代码或配置。
- 未启动外部任务；不生成 AB/CD TODO（C6）。

## 门禁自检
五项全部 passed（见 gate.json）：
- requirements_complete：R1/R2/R3 覆盖最新请求全部语义（C 路径参考统一、嵌套结构、sNaN、allow_nan 默认 False）。
- acceptance_traceable：AC1-AC7 均有 requirement_ids 与验证方式，无孤立验收。
- todos_traceable：T1-T4 均映射 requirement_ids 与 acceptance_ids，T1/T2/T3 覆盖 AC7，无孤立 TODO。
- dependencies_valid：D1-D3 无环。
- policy_preserved：C1-C6 完整（C3 扩展为含「不强制回退纯 Python」），未放宽用户约束，无 AB/CD TODO。
