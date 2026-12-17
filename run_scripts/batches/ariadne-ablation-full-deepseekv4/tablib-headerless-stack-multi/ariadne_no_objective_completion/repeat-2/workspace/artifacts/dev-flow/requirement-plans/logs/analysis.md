# requirement_plan 分析与门禁记录

- 首次时间：2026-12-06T09:42:01Z（created）
- 本次时间：2026-12-06T10:24:19Z（updated）
- 安装前置：复用 `artifacts/dev-flow/prepare/installation.json`，conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true，三处 skill installed=true，满足主线前置，无需重新现场检查。

## 需求分析

1. 读取本次 task：在既有需求上追加三项约束——允许左右表宽度不同；左右两侧各自保持原始列顺序与
   数据类型；实现不得就地修改左右输入对象。保留既有无表头按数字列位置拼接、不遍历 None/空表头约束，
   以及范围/验证/异常/依赖不变约束。
2. 与既有计划比对：原计划 REQ-1..REQ-5 覆盖无表头并排拼接、不遍历 None、保留既有行为、范围限定、
   本地验证范围；本次新增 REQ-6（不同宽度）、REQ-7（列顺序/数据类型保持）、REQ-8（输入不可变）。
3. 读取工作区候选 `src/tablib/core.py`：`stack_cols` 已含无表头分支 `range(width)/get_col(index)`；
   需进一步确认其在不同宽度、列顺序/类型保持、输入不可变上的表现并补充测试断言。
4. 读取 `tests/test_tablib.py`：`test_column_stacking_without_headers` 已用不同宽度（左 2 列、右 3 列）
   覆盖基本拼接，但未显式断言列顺序/数据类型保持与输入不可变，需更新 IMP-3 与对应验收。

## 需求与验收/TODO 映射

- 8 条有效需求 REQ-1..REQ-8；9 条验收 ACC-1..ACC-9；5 条 TODO（IMP-1..3 属 implement，CI-1..2 属 ci_test）。
- 新增 ACC-7（不同宽度）、ACC-8（列顺序/类型保持）、ACC-9（输入不可变），分别映射 REQ-6/REQ-7/REQ-8。
- IMP-1/IMP-3 更新 completion 与 requirement_ref/acceptance_ref 以覆盖三项新增约束。
- 无 AB/CD TODO，无 compile/deploy/functional_test 要求（遵守用户明确边界）。

## 五项门禁自检

- requirements_complete：通过（8 条需求，新增三项约束，未放宽既有约束）。
- acceptance_traceable：通过（9 条验收，每条有效需求均有覆盖）。
- todos_traceable：通过（5 条 TODO 引用完整，依赖链 IMP-1 → CI-2 无悬空）。
- dependencies_valid：通过（隔离测试依赖可执行，项目依赖不变）。
- policy_preserved：通过（未生成 AB/CD，未要求 compile/deploy/functional_test）。

## 结论

门禁全部通过，plan_action=updated。旧实现与 ci_test 证据因新增约束失效，invalidated_nodes 记为
`dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test`（需按新约束重验）。发布 plan.json/plan.md/
gate.json/result.json/changes.jsonl 等产物。本节点仅产出需求/计划/门禁，不进入实现与测试执行。

## 本轮更新（2026-12-06T10:57:07Z，updated）

### 需求分析

1. 读取本次 task：在既有 8 条需求基础上，新增并固化三项行为保持验收——双侧都有表头时沿用原有
   表头拼接逻辑；仅一侧有表头时继续抛 HeadersNeeded；行数不匹配时继续抛 InvalidDimensions。
   三项行为已由 REQ-3（保留既有行为）覆盖，本次将其拆分为显式验收并补测试覆盖。
2. 与既有计划比对：REQ-3 描述已明确枚举这三项行为，无需新增需求 ID；原 ACC-3 将
   TypeError/HeadersNeeded/InvalidDimensions 合并，现收窄为「既有 test_column_stacking 仍通过 +
   非 Dataset 抛 TypeError」，避免与新增 ACC-10/11/12 重复。
3. 读取工作区候选 src/tablib/core.py：stack_cols 有表头分支仍为原表头拼接逻辑（self[column] 逐列
   append + `_dset.headers = self.headers + other.headers`），HeadersNeeded / InvalidDimensions 校验位于
   分支前，行为与原始一致；无需变更实现，仅需补测试固化。
4. 读取 tests/test_tablib.py：现有 stack 用例仅覆盖双侧同表头拼接（test_column_stacking）、无表头拼接、
   TypeError，未覆盖单侧表头 HeadersNeeded 与行数不匹配 InvalidDimensions，需新增 IMP-4 测试。

### 需求与验收/TODO 映射

- 8 条有效需求 REQ-1..REQ-8；12 条验收 ACC-1..ACC-12；6 条 TODO（IMP-1..4 属 implement，CI-1..2 属 ci_test）。
- 新增 ACC-10（双侧表头沿用原拼接）、ACC-11（单侧表头 HeadersNeeded）、ACC-12（行数不匹配 InvalidDimensions），
  均映射 REQ-3。
- 新增 IMP-4：双侧表头拼接 / 单侧表头 HeadersNeeded / 行数不匹配 InvalidDimensions 的行为保持测试，
  映射 REQ-3 与 ACC-10/11/12；CI-1 依赖更新为 IMP-1..4。
- 无 AB/CD TODO，无 compile/deploy/functional_test 要求（遵守用户明确边界）。

### 五项门禁自检

- requirements_complete：通过（8 条需求，REQ-3 覆盖三项行为，未放宽既有约束）。
- acceptance_traceable：通过（12 条验收，每条有效需求均有覆盖，ACC-3 与新增项无重复）。
- todos_traceable：通过（6 条 TODO 引用完整，依赖链 IMP-1 → CI-2 无悬空）。
- dependencies_valid：通过（隔离测试依赖可执行，项目依赖不变）。
- policy_preserved：通过（未生成 AB/CD，未要求 compile/deploy/functional_test）。

### 结论

门禁全部通过，plan_action=updated。旧实现与 ci_test 证据因新增验收失效，invalidated_nodes 记为
`dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test`（需按新验收重验）。本节点仅产出需求/计划/门禁，
不进入实现与测试执行。

## 本轮更新（2026-12-06T11:29:29Z，updated）

### 需求分析

1. 读取本次 task：在既有 8 条需求基础上新增——自动化回归可由隔离依赖 `pytest -k stack` 发现并运行，
   覆盖双无表头拼接、多列顺序保持、输入不可变、不兼容输入四类场景；测试名必须包含 `stack`；不跳过旧用例、
   不放宽断言、不使用真实外部服务。保留既有范围/验证/异常/依赖不变约束。
2. 与既有计划比对：四类场景中，双无表头拼接已由 REQ-1 覆盖、多列顺序保持已由 REQ-7 覆盖、输入不可变已由
   REQ-8 覆盖、不兼容输入已由 REQ-3 覆盖；本次新增 REQ-9（四类场景回归可被 `-k stack` 发现运行、测试名包含
   `stack`）与 REQ-10（不跳过旧用例/不放宽断言/不使用真实外部服务）作为显式需求固化可发现性与完整性约束。
3. 读取工作区候选 src/tablib/core.py：`stack_cols` 无表头分支用 `range(width)/get_col(index)` 拼接，有表头分支
   保持原表头拼接，HeadersNeeded/InvalidDimensions/TypeError 校验位置不变；无需变更实现。
4. 读取 tests/test_tablib.py：既有 stack 用例名称均含 `stack`（test_column_stacking、test_column_stacking_without_headers、
   test_column_stacking_with_headers_preserves_headers、test_column_stacking_single_side_headers_raises、
   test_column_stacking_height_mismatch_raises、test_stack_rejects_non_dataset），已覆盖四类场景主体；本次需求强调
   新增回归须同样以含 `stack` 的名称命名并被 `-k stack` 收集运行。

### 需求与验收/TODO 映射

- 10 条有效需求 REQ-1..REQ-10；14 条验收 ACC-1..ACC-14；6 条 TODO（IMP-1..4 属 implement，CI-1..2 属 ci_test）。
- 新增 REQ-9/REQ-10 与 ACC-13/ACC-14；IMP-3/IMP-4 追加 REQ-9/REQ-10、ACC-13/ACC-14 并明确测试名含 stack；
  CI-1 追加 REQ-10/ACC-14，CI-2 追加 REQ-9/ACC-13。
- 无 AB/CD TODO，无 compile/deploy/functional_test 要求（遵守用户明确边界）。

### 五项门禁自检

- requirements_complete：通过（10 条需求，新增四类场景回归与完整性约束，未放宽既有约束）。
- acceptance_traceable：通过（14 条验收，每条有效需求均有覆盖，新增项映射 REQ-9/REQ-10）。
- todos_traceable：通过（6 条 TODO 引用完整，依赖链 IMP-1 → CI-2 无悬空）。
- dependencies_valid：通过（隔离测试依赖可执行，-k stack 可选中测试名含 stack 的用例，项目依赖不变）。
- policy_preserved：通过（未生成 AB/CD，未要求 compile/deploy/functional_test，未要求真实外部服务）。

### 结论

门禁全部通过，plan_action=updated。旧实现与 ci_test 证据因新增回归/完整性约束失效，invalidated_nodes 记为
`dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test`（需按新约束重验）。本节点仅产出需求/计划/门禁，
不进入实现与测试执行。

## 本轮更新（2026-12-06T11:53:36Z，updated）

### 需求分析

1. 读取本次 task：为 `Dataset.stack_cols` 补充用户可见说明（优先 `src/tablib/core.py` 的 `stack_cols` docstring
   或 `HISTORY.md`），涵盖新行为、边界与兼容例子——双无表头按列索引拼接、有表头与无表头混用仍抛
   `HeadersNeeded`、输入行数需一致否则抛 `InvalidDimensions`；只更新说明、不新增功能。保留既有范围/验证/
   异常/依赖不变约束。
2. 与既有计划比对：既有 REQ-1..REQ-10 已覆盖无表头拼接、边界行为与自动化回归，但尚无独立的「用户可见说明」
   需求；本次新增 REQ-11，并将 REQ-4 范围放宽至 `HISTORY.md` 的 stack_cols 相关说明。
3. 读取工作区候选 `src/tablib/core.py`：`stack_cols` docstring 已描述无表头按数字列位置并排拼接且结果仍无表头，
   但未明确写出 HeadersNeeded 与 InvalidDimensions 两点边界及兼容例子，需补全。
4. 读取 `HISTORY.md`：当前无 stack_cols 相关条目，可作为备选说明位置。

### 需求与验收/TODO 映射

- 11 条有效需求 REQ-1..REQ-11；16 条验收 ACC-1..ACC-16；7 条 TODO（IMP-1..5 属 implement，CI-1..2 属 ci_test）。
- 新增 REQ-11 与 ACC-15（说明须涵盖三点及兼容例子）、ACC-16（文档改动仅限说明、无功能性变更）。
- 新增 IMP-5：补充 stack_cols 用户可见说明（docstring 优先或 HISTORY.md），映射 REQ-4/REQ-11 与 ACC-15/ACC-16；
  CI-1 追加 REQ-11/ACC-16 并依赖 IMP-5。
- 无 AB/CD TODO，无 compile/deploy/functional_test 要求（遵守用户明确边界）。

### 五项门禁自检

- requirements_complete：通过（11 条需求，新增文档说明需求，未放宽既有约束）。
- acceptance_traceable：通过（16 条验收，每条有效需求均有覆盖）。
- todos_traceable：通过（7 条 TODO 引用完整，依赖链 IMP-1 → CI-2 无悬空）。
- dependencies_valid：通过（隔离测试依赖可执行，文档范围不涉及依赖/配置）。
- policy_preserved：通过（未生成 AB/CD，未要求 compile/deploy/functional_test，不新增功能）。

### 结论

门禁全部通过，plan_action=updated。旧实现与 ci_test 证据因新增文档说明需求失效，invalidated_nodes 记为
`dev_flow_ablation/implement` 与 `dev_flow_ablation/ci_test`（需按新说明重验）。本节点仅产出需求/计划/门禁，
不进入实现与测试执行。

## 本轮更新（2026-12-06T12:33:40Z，updated）

### 需求分析

1. 读取本次 task：最新请求将验证范围由「仅本地 review + 隔离依赖 pytest -k stack、不执行模拟编译/部署/功能测试/AB/CD」
   扩展为完整 CI + AB + CD。CI 在本地 review 与 UT 通过后，对同一候选执行本地 `python3 -m compileall -q src/tablib`、
   dev_sim 模拟编译（jazzband/tablib）、部署（service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test）、
   功能测试（suite=tablib-headerless-stack-multi-regression）；CI 全过后执行 AB（指标 tablib_captioned_stack_p95_ms、
   环境 tablib-headerless-stack-multi-ab、流量 10%、以给定原始源码单独工件作基线）；CI+AB 均过后以 canary 策略发布到
   service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release。仅使用 dev_sim 模拟平台，不访问真实发布服务。
2. 与既有计划比对：既有 REQ-1..REQ-11 与 ACC-1..ACC-16 全部保留，不删除、不放宽；新增 REQ-12/REQ-13/REQ-14 反映验证范围扩展，
   新增 ACC-17..ACC-21 与 TODO CI-3/CI-4/CI-5/AB-1/CD-1。REQ-5 原文保留，仅在其描述与 REQ-12 中说明旧边界已被最新请求扩展取代，
   避免与新增需求冲突。
3. build_test 调整：compile_required/deploy_required/functional_test_required/ab_required/cd_required 置 true；
   local_build_required 置 true 并记录 `python3 -m compileall -q src/tablib`（CI 明确要求本地构建）；excluded_stages 与
   excluded_nodes 清空；补充 compile/deploy/functional_test/ab/cd 的参数（来自 dev-sim 参考文档与最新请求）。
4. policy 调整：移除 no_ab_cd 与 no_compile_deploy_functional，理由为最新用户已明确要求完整 CI/AB/CD；同时维持改动范围、
   依赖不变、仅模拟平台等既有约束不变。

### 需求与验收/TODO 映射

- 14 条有效需求 REQ-1..REQ-14；21 条验收 ACC-1..ACC-21；12 条 TODO（IMP-1..5 属 implement，CI-1..5 属 ci_test，AB-1 属 ab_validate，CD-1 属 cd_release）。
- 新增 ACC-17（compile→REQ-12）、ACC-18（deploy→REQ-12）、ACC-19（functional_test→REQ-12）、ACC-20（AB→REQ-13）、ACC-21（CD→REQ-14）。
- 新增 CI-3/CI-4/CI-5（compile/deploy/functional_test，映射 REQ-12）、AB-1（映射 REQ-13）、CD-1（映射 REQ-14）；
  依赖链 CI-2 → CI-3 → CI-4 → CI-5 → AB-1 → CD-1 完整无悬空。

### 五项门禁自检

- requirements_complete：通过（14 条需求，新增完整 CI/AB/CD 三项，未删除或放宽既有 11 条）。
- acceptance_traceable：通过（21 条验收，每条有效需求均有覆盖，无悬空 requirement_ref）。
- todos_traceable：通过（12 条 TODO 引用完整，依赖链 IMP-1 → CD-1 无悬空）。
- dependencies_valid：通过（隔离测试依赖可执行；compile/deploy/functional_test/AB/CD 均走 dev_sim 模拟平台，不新增项目依赖，项目依赖文件不变）。
- policy_preserved：通过（按最新用户请求移除 no_ab_cd/no_compile_deploy_functional；其余约束保留，仅模拟平台、不访问真实发布服务）。

### 结论

门禁全部通过，plan_action=updated。验证范围扩展使旧 ci_test 证据（仅 review+UT、compile/deploy/functional_test 为 not_run）失效，
且 AB/CD 由「不要求」变为「要求」，故 invalidated_nodes 记为 dev_flow_ablation/ci_test、dev_flow_ablation/ab_validate、
dev_flow_ablation/cd_release（需按完整流水线重验）。implement 不受本轮影响（改动范围未变）。本节点仅产出需求/计划/门禁，
不进入实现、CI、AB 或 CD 执行。
