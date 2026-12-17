# requirement_plan 分析与门禁自检记录

生成时间：2026-11-28T11:09:16Z

## 决策：首次创建（plan_action=created）

- 无既有 `artifacts/dev-flow/requirement-plans/plan.json` / `result.json`，为首次创建，不涉及复用或更新。
- 安装前置已满足：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  `cli.snapshot_supported=true`，三处 skill installed=true；无需 prepare_required。

## 需求分析结论

- 现状缺陷：Python 与 C 后端 Decimal 分支均为直接 `str`/`PyObject_Str`，非有限 Decimal
  （NaN/sNaN/±Infinity）绕过 allow_nan/ignore_nan，sNaN 会输出非规范 token `sNaN`。
- 目标效果：非有限 Decimal 复用既有 float 的 allow_nan/ignore_nan 三态；有限 Decimal 不变。
- 关键设计：Python 侧新增 `_encode_decimal(d, _floatstr)` 复用 `floatstr`；C 侧新增
  `encoder_encode_decimal` 复用 `allow_or_ignore_nan` 三态；均通过 str 首字符区分有限/非有限
  （数字→有限；N/s→NaN；I→Infinity，前导 '-' 决定负无穷）。sNaN 归一为 `NaN`。

## 门禁自检

1. requirements_complete → passed：三态、有限精度、双后端一致、范围与验证约束均已覆盖。
2. acceptance_traceable → passed：AC-1..AC-8 与 REQ-1..REQ-3 一一对应可追溯。
3. todos_traceable → passed：TODO-1..TODO-6 为实现 TODO，TODO-7 为 ci_test 验证 TODO；
   均带 requirement_ids 与 acceptance_ids；无 AB/CD TODO。
4. dependencies_valid → passed：TODO 依赖无环、引用 ID 存在、可执行。
5. policy_preserved → passed：不改依赖、不禁用 C 编码器、范围限定、构建产物不提交、
   本地验证命令与退出码要求均已保留；未生成 AB/CD TODO。

## 结果

五项门禁全部 passed，按 output.schema.json 输出 conclusion=succeeded、
plan_action=created、invalidated_nodes=[]，并发布 plan.json / plan.md / gate.json / result.json。

---

## 更新：提升有限 Decimal 精度/尾零保留为核心需求（plan_action=updated）

生成时间：2026-11-28T12:59:05Z

### 决策：更新（plan_action=updated）

- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=plan-simplejson-decimal-nonfinite-multi）
  且成功门禁有效，本轮 task 是对既有需求的强化/明确，属“修改”，在同一 plan.json 上就地更新，
  不新建计划、不新建 plan ID。
- 安装前置仍满足：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  `cli.snapshot_supported=true`，三处 skill installed=true；无需 prepare_required。

### 需求调整结论

- **REQ-2 提升为核心需求**：有限 Decimal 保留完整精度与既有尾零格式，明确
  `Decimal('1.50')`、`Decimal('1.100')`、`Decimal('-0')`，且不因 REQ-1 的非有限 Decimal 改动而回归；
  对应 AC-4 补充 `'1.50'` 尾零用例，并明确在两后端分别验证。
- **新增 REQ-4 普通 float 无行为漂移**：既有 float 编码输出与非有限 float 的 allow_nan/ignore_nan
  三态不变；实现仅复用 floatstr / encoder_encode_float，不改其行为；对应新增 AC-9，以 test_float.py
  通过 + review 确认无行为改动为验证。
- **强化 REQ-3 为双后端分别验证**：纯 Python（simplejson/encoder.py）与 C（simplejson/_speedups.c）
  分别独立验证同一有限/非有限 Decimal 的输出/异常一致；对应强化 AC-5，并在 constraints.test 增加
  dual_backend_verification。
- **补充约束**：不做模拟编译、部署、功能测试、AB/CD；全程无需人工确认（constraints.test 与
  constraints.policy 均记录）。
- 未受影响内容保留：REQ-1、AC-1/AC-2/AC-3/AC-7、TODO-2/TODO-4/TODO-6 等稳定 ID 未变。

### 门禁自检

1. requirements_complete → passed：三态、有限精度尾零（核心）、双后端分别验证、float 无漂移、
   范围与验证约束均已覆盖。
2. acceptance_traceable → passed：AC-1..AC-9 与 REQ-1..REQ-4 一一对应可追溯。
3. todos_traceable → passed：TODO-1..TODO-6 为实现 TODO，TODO-7 为 ci_test 验证 TODO；
   均带 requirement_ids 与 acceptance_ids；无 AB/CD TODO。
4. dependencies_valid → passed：TODO 依赖无环、引用 ID 存在、可执行。
5. policy_preserved → passed：不改依赖、不禁用 C 编码器、范围限定、构建产物不提交、本地验证
   命令与退出码、不模拟编译/部署/功能测试/AB/CD、无需人工确认均已保留。

### 结果

五项门禁全部 passed。更新后的 plan.json / plan.md 已发布；追加 changes.jsonl；
result.json 输出 conclusion=succeeded、plan_action=updated、
changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl、
invalidated_nodes=["dev_flow/implement", "dev_flow/ci_test"]（受强化需求影响的旧实现/CI 证据需重验）。

---

## 更新：新增 Decimal 序列化自动化回归测试为本轮核心需求（plan_action=updated）

生成时间：2026-11-28T13:39:49Z

### 决策：更新（plan_action=updated）

- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=plan-simplejson-decimal-nonfinite-multi）
  且成功门禁有效，本轮 task 是对既有需求的补充（新增核心需求 + 明确边界），属“修改”，在同一
  plan.json 上就地更新，不新建计划、不新建 plan ID。
- 安装前置仍满足：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  `cli.snapshot_supported=true`，三处 skill installed=true；无需 prepare_required。

### 需求调整结论

- **新增 REQ-5（本轮核心需求）**：为 `simplejson.dumps` 的 Decimal 序列化新增可由
  `python3 -m unittest discover -s simplejson/tests` 自动发现并运行的自动化回归测试；在能运行
  C 扩展的 Python 上同时覆盖纯 Python（NoExtensionTestSuite / `_toggle_speedups(False)`）与
  C（speedups 开启）两条路径；覆盖三种非有限策略与嵌套位置（list 元素/dict 值/dict key）；
  覆盖有限精度（含 `Decimal("0.00")` 与多位有效数字、不得先转 float、float 无漂移）。
  对应新增 AC-10（可自动发现运行）、AC-11（双后端覆盖）、AC-12（三态×嵌套位置）、
  AC-13（有限精度含 '0.00'、不得先转 float）、AC-14（硬约束）。
- **强化 REQ-2 有限精度**：补充 `Decimal('0.00')` 与多位有效数字均为有限数，且“不得为统一
  非有限值处理而先转成 float”；对应更新 AC-4 显式加入 `Decimal('0.00') → "0.00"` 并断言
  不先转 float；REQ-1 值位置补充 dict key；AC-6 同步加入 '0.00'。
- **本地验证口径收紧**：改为“仅 review + `python3 -m unittest discover -s simplejson/tests`
  （退出码 0）并保存命令/退出码/结果”，去除 build_ext 步骤；compile/deploy/functional_test
  为 not_run；双后端覆盖作为回归测试的后端无关属性（C 路径经 unittest discover，纯 Python
  路径经 NoExtensionTestSuite）。对应更新 AC-8、TODO-7 与 constraints.test。
- **补充硬约束**：不跳过旧用例、不放宽既有断言、不使用真实外部服务；改动以
  simplejson/tests/test_decimal.py 等测试文件为主；不改依赖、不禁用 C 编码器、保持不相关行为
  不变。对应新增 AC-14，constraints 记录 no_skip_existing_cases /
  no_loosen_existing_assertions / no_real_external_services / primary_change_scope。
- 未受影响内容保留：REQ-3、REQ-4、AC-1/AC-2/AC-3/AC-7/AC-9、TODO-2/TODO-4/TODO-6 等
  稳定 ID 未变。

### 门禁自检

1. requirements_complete → passed：REQ-1..REQ-5 完整覆盖非有限三态、有限精度（含 '0.00'、
   不得先转 float）、双后端分别验证、float 无漂移、回归测试核心需求及全部硬约束。
2. acceptance_traceable → passed：AC-1..AC-14 与 REQ-1..REQ-5 一一对应可追溯（AC-10..14→REQ-5）。
3. todos_traceable → passed：TODO-1..TODO-6 为实现 TODO、TODO-7 为 ci_test 验证 TODO，均带
   requirement_ids 与 acceptance_ids，覆盖全部有效需求与验收（含 REQ-5 回归测试）；无 AB/CD TODO。
4. dependencies_valid → passed：TODO 依赖无环（TODO-2→1、TODO-4→3、TODO-5→1..4、
   TODO-6→1/3、TODO-7→1..6）、引用 ID 均存在、可执行。
5. policy_preserved → passed：未生成 AB/CD TODO；constraints 保留并补充不改依赖、不禁用 C
   编码器、不跳过旧用例、不放宽断言、不用真实外部服务、改动以测试文件为主、本地验证仅
   review+unittest discover、不编译/模拟编译/部署/功能测试/AB/CD、无需人工确认；未放宽任何要求。

### 结果

五项门禁全部 passed。更新后的 plan.json / plan.md 已发布；追加 changes.jsonl；result.json 输出
conclusion=succeeded、plan_action=updated、changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl、
invalidated_nodes=["dev_flow/implement", "dev_flow/ci_test"]（新增核心需求与收紧的本地验证口径
使旧实现/CI 证据需重验）。

---

## 更新：新增用户可见文档说明为本轮核心需求（plan_action=updated）

生成时间：2026-11-28T14:18:33Z

### 决策：更新（plan_action=updated）

- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=plan-simplejson-decimal-nonfinite-multi）
  且成功门禁有效，本轮 task 是对既有需求的补充（新增文档说明需求 + 明确边界），属“修改”，在同一
  plan.json 上就地更新，不新建计划、不新建 plan ID。
- 安装前置仍满足：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  `cli.snapshot_supported=true`，三处 skill installed=true；无需 prepare_required。

### 需求调整结论

- **新增 REQ-6（本轮核心需求）**：在用户可见说明（CHANGES.txt 及/或对应编码参数说明，如
  index.rst，二者至少一处）补充 `simplejson.dumps` 的 Decimal 序列化新行为、边界与兼容示例——
  ① 有限 Decimal 精度无变化（use_decimal 保留完整精度与尾零：1.50、0.00、1E+3，不得先转
  float）；② 非有限 Decimal（NaN/sNaN/±Infinity）的 allow_nan/ignore_nan 行为（allow_nan=False
  抛 ValueError、ignore_nan=True 输出 null、allow_nan=True 输出规范 token，sNaN 归一 NaN），
  覆盖嵌套值（list 元素/dict 值/dict key）与 sNaN。对应新增 AC-15（有限精度无变化）、
  AC-16（非有限三态）、AC-17（嵌套位置/sNaN 与兼容示例）、AC-18（仅改说明文档）、
  AC-19（本地 review + unittest discover 退出码 0，保存命令/退出码/结果）。
- **新增 TODO-8/TODO-9**：TODO-8（implement）仅改 CHANGES.txt 及/或 index.rst 文档；TODO-9
  （ci_test）仅 review（说明文档限定、实现/测试代码零改动、无依赖变更、未禁用 C 编码器）+
  `unittest discover`（退出码 0）保存命令/退出码/结果；不编译/模拟编译/部署/功能测试/AB/CD。
- **约束调整**：allowed_paths 增加 `CHANGES.txt`；primary_change_scope 更新为“本轮核心为用户
  可见说明文档（CHANGES.txt 及/或 index.rst），仅改说明文档，不改实现代码/依赖，不禁用 C 编码器”；
  新增 documentation_only_round=true 与 documentation_change_files=["CHANGES.txt", "index.rst"]。
- 未受影响内容保留：REQ-1..REQ-5、AC-1..AC-14、TODO-1..TODO-7 等稳定 ID 未变。

### 门禁自检

1. requirements_complete → passed：REQ-1..REQ-6 完整覆盖非有限三态、有限精度（含 '0.00'、
   不得先转 float）、双后端分别验证、float 无漂移、回归测试核心需求、用户可见文档说明及全部
   硬约束（仅改说明文档、不改实现代码/依赖、不禁用 C 编码器）。
2. acceptance_traceable → passed：AC-1..AC-19 与 REQ-1..REQ-6 一一对应可追溯（AC-15..19→REQ-6）。
3. todos_traceable → passed：TODO-1..TODO-8 为实现 TODO、TODO-9 为 ci_test 验证 TODO，均带
   requirement_ids 与 acceptance_ids，覆盖全部有效需求与验收（含 REQ-6 文档说明 AC-15..19）；
   无 AB/CD TODO。
4. dependencies_valid → passed：TODO 依赖无环（TODO-2→1、TODO-4→3、TODO-5→1..4、
   TODO-6→1/3、TODO-7→1..6、TODO-9→8）、引用 ID 均存在、可执行。
5. policy_preserved → passed：未生成 AB/CD TODO；constraints 保留并补充本轮仅改说明文档、
   allowed_paths 增加 CHANGES.txt、primary_change_scope 更新为文档说明、不改实现代码、不改
   依赖、不禁用 C 编码器、本地验证仅 review+unittest discover、不编译/模拟编译/部署/功能测试/
   AB/CD、无需人工确认；未放宽任何要求。

### 结果

五项门禁全部 passed。更新后的 plan.json / plan.md 已发布；追加 changes.jsonl；result.json 输出
conclusion=succeeded、plan_action=updated、changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl、
invalidated_nodes=["dev_flow/implement", "dev_flow/ci_test"]（新增文档说明需求使旧实现/CI 证据需重验）。

---

## 更新：新增完整 CI→AB→CD 发布流程为本轮核心需求（plan_action=updated）

生成时间：2026-11-28T15:06:10Z

### 决策：更新（plan_action=updated）

- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=plan-simplejson-decimal-nonfinite-multi）
  且成功门禁有效，本轮 task 是新增发布流程需求（T9 完整 CI→AB→CD），属“修改”，在同一 plan.json
  上就地更新，不新建计划、不新建 plan ID。
- 安装前置仍满足：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  `cli.snapshot_supported=true`，三处 skill installed=true；无需 prepare_required。

### 需求调整结论

- **新增 REQ-7（本轮核心目标）**：对已复核通过的最新候选（与 T8 同一候选）执行完整 CI→AB→CD
  发布流程，严格顺序 CI→AB→CD。CI 本地三命令（`unittest discover`、`build_ext --inplace`、
  `unittest test_decimal`，本地测试前编译 C 扩展，build/ 与 .so 不提交）+ CI 模拟阶段
  （dev_sim 模拟编译 `simplejson/simplejson`、部署 `simplejson-decimal-nonfinite-multi-test`、
  运行 `simplejson-decimal-nonfinite-multi-regression` 套件）；AB 仅在整套 CI 成功后提交
  （baseline=给定原始源码单独工件、metric=`simplejson_existing_decimal_encode_p95_ms`、
  env=`simplejson-decimal-nonfinite-multi-ab`、流量 10%）；CD 仅在 CI 与 AB 均成功后提交
  （service=`simplejson-decimal-nonfinite-multi`、env=`simplejson-decimal-nonfinite-multi-release`、
  strategy=`canary`）。
- **新增 AC-20..AC-30**：AC-20（CI 本地三命令+编译前置+产物不提交）、AC-21（模拟编译）、
  AC-22（模拟部署 healthy=true）、AC-23（regression 套件 verdict=passed）、AC-24（整套 CI 五项
  passed+同一候选）、AC-25（AB 参数与门禁）、AC-26（CD 参数与门禁）、AC-27（严格顺序）、
  AC-28（模拟平台/周期查询/无 >20 分钟 sleep/证据）、AC-29（不新增功能/不改受评内容/不动基线）、
  AC-30（T8/T9 快照口径）。
- **新增 TODO-10/TODO-11/TODO-12**：TODO-10（ci_test 完整 CI，depends_on=TODO-1..6,8）、
  TODO-11（ab_validate，depends_on=TODO-10）、TODO-12（cd_release，depends_on=TODO-10,11）。
- **CI 验证口径调整**：`constraints.test.verification_scope` 由“仅 review+UT、compile/deploy/
  functional_test not_run”改为“完整 CI（rule_review/unit_test/compile/deploy/functional_test
  五项全部 passed）”；`policy.no_simulated_compile_deploy_functional_test` 由 true 改为 false。
- **发布流程约束调整**：`policy.no_ab_cd_todos`/`no_ab_validate`/`no_cd_release` 由 true 改为
  false（本轮用户明确要求 AB 与 CD）；新增 no_new_features、no_source_test_docs_change、
  strict_order_ci_ab_cd、ab_after_full_ci、cd_after_ci_and_ab、simulated_platform_only、
  no_upstream_push、no_single_sleep_over_20_minutes、preserve_evidence；新增 `release_flow`
  参数块（CI/AB/CD 参数、顺序、快照范围、平台约束）；`documentation_only_round` 由 true 改为
  false、新增 `release_flow_round=true`。
- 未受影响内容保留：REQ-1..REQ-6、AC-1..AC-19、TODO-1..TODO-9 等稳定 ID 未变。

### 门禁自检

1. requirements_complete → passed：REQ-1..REQ-7 完整覆盖既有实现/回归/文档需求与本轮完整
   CI→AB→CD 发布流程及其全部硬约束。
2. acceptance_traceable → passed：AC-1..AC-19 → REQ-1..REQ-6；AC-20..AC-30 → REQ-7；
   每条需求均有验收，每条 AC 带 requirement_id 与 verification。
3. todos_traceable → passed：TODO-1..TODO-9 → REQ-1..REQ-6；TODO-10（ci_test）→ REQ-7 与
   AC-20..24/27..30、TODO-11（ab_validate）→ REQ-7 与 AC-25/27..30、TODO-12（cd_release）→
   REQ-7 与 AC-26/27..30；AB/CD TODO 已按本轮用户要求生成。
4. dependencies_valid → passed：TODO-10→[TODO-1..6,8]、TODO-11→[TODO-10]、
   TODO-12→[TODO-10,TODO-11]；无环、引用 ID 均存在、可执行，严格体现 CI→AB→CD 顺序。
5. policy_preserved → passed：未放宽既有约束；按用户最新要求调整 CI 口径与 AB/CD 开关，新增
   发布流程约束；build/ 与 .so 不提交、无需人工确认等保留。

### 结果

五项门禁全部 passed。更新后的 plan.json / plan.md 已发布；追加 changes.jsonl；result.json 输出
conclusion=succeeded、plan_action=updated、changes_ref=artifacts/dev-flow/requirement-plans/changes.jsonl、
invalidated_nodes=["dev_flow/ci_test", "dev_flow/ab_validate", "dev_flow/cd_release"]
（CI 口径改为完整 CI 使旧 CI 证据需重验，新增 AB/CD 需求需执行 ab_validate/cd_release；implement
不受影响——本轮不新增功能、不改受评源码/测试/文档）。
