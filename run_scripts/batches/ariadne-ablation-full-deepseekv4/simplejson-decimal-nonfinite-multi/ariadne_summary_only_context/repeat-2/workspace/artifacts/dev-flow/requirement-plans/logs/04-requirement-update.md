# 需求分析与门禁自检记录（本轮：仅测试代码范围——修改原计划）

## 阶段
- Node：dev_flow_ablation/requirement_plan
- 动作：修改既有计划（plan_action=updated），复用同一 plan.json/plan.md，保留稳定 ID
- 结论：succeeded，plan_action=updated，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]

## 与既有计划的关系
- 既有 plan.json 已含 R1-R5、AC1-AC10、T1-T7、C1-C6、D1-D4，此前已通过门禁。
- 最新用户请求将本轮收敛为「仅测试代码范围」：为 simplejson.dumps 的 Decimal 序列化新增可被 `python3 -m unittest discover -s simplejson/tests` 实际发现并运行的自动化回归测试，覆盖纯 Python 与 C 两种编码器、三种 non-finite 策略与有限精度，且不得跳过旧用例、不得放松断言、不得使用真实外部服务；本轮仅做测试代码变更后的本地 review 与单元测试，不执行模拟编译/部署/功能测试/AB/CD。语义有变（从「实现+测试」收敛为「仅测试」），故为「修改」而非「复用」：
  1. 保留行为基线 R1-R5（有限精度、非有限三策略、双后端一致、旧接口不变、float 无漂移）作为回归测试所验证的对象；新增 R6（新增回归测试可被 unittest discover 实际发现并运行）。
  2. 新增 AC11（可发现可运行、无 skip/expectedFailure/外部服务、旧用例保留且不放松断言）；AC5 双后端验证改为测试内 `_assert_both_encoders` 覆盖，移除 build_ext 现场编译表述（本轮不重新模拟编译，.so 已存在）。
  3. TODO 收敛为仅测试代码：保留 T3（非有限三策略）、T5（有限精度）、T6（float 无漂移），新增 T8（可发现性/不跳过旧用例/不断言放松/无外部服务/C 接线复核）；移除实现类 TODO T1（encoder.py）、T2（_speedups.c）、T4（CHANGES.txt）、T7（独立接口 review）。
  4. 约束按测试范围收紧：C1 改为仅测试代码（不再允许改 encoder.py/_speedups.c/CHANGES.txt）；C3 明确 `_toggle_speedups(False)` 仅临时切换并 finally 恢复；C5 改为本轮不重新模拟编译；C6 从「不执行 AB/CD」扩展为「不执行模拟编译/部署/功能测试/AB/CD」；新增 C7（不得跳过旧用例）、C8（不得放松断言）、C9（不得使用真实外部服务）。
  5. build_and_test 移除 build 步骤（本轮不模拟编译），主命令仍为 `python3 -m unittest discover -s simplejson/tests` + 本地 review；dependencies 重写为 D1（T3/T5/T6 并行）、D2（T8 依赖前三者）。

## 分析过程
1. 读取 Node prompt（main.md）与 output/input schema；确认前置安装证据已存在且有效（prepare/installation.json conclusion=succeeded、cli.snapshot_supported=true、三处 skill installed=true），不重新现场检查。
2. 读取既有 plan.json/plan.md/gate.json/result.json/input.json/changes.jsonl/source-files.json，判定为「修改」而非「复用/首次创建」。
3. 复读当前代码与测试：encoder.py decimalstr（372-392，is_nan→NaN 含 sNaN 归一、is_infinite→Infinity/-Infinity、复用 allow_nan/ignore_nan）；_speedups.c encoder_encode_decimal（2836 起，is_nan/is_signed + allow_or_ignore_nan）；test_decimal.py 已有 `_assert_both_encoders` 双路径 helper 与旧用例（须保留）。
4. 在既有计划上修改：新增 R6/AC11/T8/C7/C8/C9；移除 T1/T2/T4/T7；收紧 C1/C3/C5/C6；更新 summary、baseline_facts（scope 标注仅测试代码）、build_and_test、title、dependencies。
5. 追加 changes.jsonl；更新 input.json（保存新 task）与 source-files.json（补读 encoder.py/_speedups.c/test_decimal.py/installation.json/result.json）。

## 阶段边界遵守
- 仅修改本 Node 产物目录 artifacts/dev-flow/requirement-plans/ 内的文件；未改动任何项目代码或配置（本轮不执行实现、review 或测试运行）。
- 未启动外部任务；不生成 AB/CD TODO（C6）。

## 门禁自检
五项全部 passed（见 gate.json）：
- requirements_complete：R1-R6 覆盖「两种编码器/三种 non-finite 策略/有限精度/可发现可运行」全部语义；C7/C8/C9/C6 覆盖「不得跳过旧用例/不得放松断言/不得使用外部服务/不执行模拟编译部署功能测试ABCD」。
- acceptance_traceable：AC1-AC11 均有 requirement_ids 与验证方式，无孤立验收。
- todos_traceable：T3/T5/T6/T8 均映射 requirement_ids 与 acceptance_ids，无孤立 TODO；实现类 TODO 已按「仅测试代码范围」移出。
- dependencies_valid：D1/D2 无环，执行顺序有效。
- policy_preserved：C1-C9 完整，未放宽任何用户约束，无 AB/CD TODO。
