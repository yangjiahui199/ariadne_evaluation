# requirement_plan 分析与自检日志（首次创建）

- 时间：2026-12-06T08:38:11Z
- 结论：首次创建（无既有 artifacts/dev-flow/requirement-plans/ 产物）
- plan_action：created

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json conclusion=succeeded，CLI 与三处 skill installed=true、cli.snapshot_supported=true，前置满足。
2. 需求：两个无表头且同行数 Dataset 可用 stack_cols 按列拼接、结果无表头、不遍历 None。
3. 基线缺陷：src/tablib/core.py stack_cols 在两侧 headers=None 时 `for column in self.headers` 迭代 None 崩溃；修复为无表头按 range(width)+get_col(i) 数字列位置拼接。
4. 范围：仅 core.py 的 stack_cols 及其 docstring、tests/test_tablib.py 相关测试；公开说明经 docs/api.rst autoclass 自动渲染 docstring，不改 rst。
5. AB/CD：用户未要求，不生成 AB/CD TODO。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（追加需求）

- 时间：2026-12-06T09:31:19Z
- 结论：修改原计划（plan_action=updated）
- 触发：本次 task 追加「不同宽度的左右表按列拼接时保持各侧列顺序与数据类型、不得就地修改输入」

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json 已 conclusion=succeeded，按约定不重新现场检查。
2. 与既有计划关系：既有 REQ-1 已覆盖「同行数、按数字列位置、各侧列在前/在后」，但未显式声明「允许左右宽度不同」；「数据类型保持」与「不得就地修改输入」为新增需求。
3. 修改动作：
   - REQ-1 detail 明确「左右宽度可以不同、各侧保持原相对顺序、结果宽度=n+m」。
   - 新增 REQ-7（列顺序与数据类型保持）、REQ-8（不就地修改输入）。
   - 新增 AC-9（不同宽度）、AC-10（数据类型）、AC-11（输入不变）；AC-6 覆盖范围扩展至 AC-9..AC-11。
   - TODO-1/TODO-3 的 requirements/acceptance 与 completion 同步扩展，TODO-2/TODO-4 与既有 DEP/constraints 保持不变。
4. 约束与验证：保留既有改动范围、隔离测试依赖安装命令、UT 命令、只 review+UT、不编译/部署/功能/AB/CD、无需人工确认；不生成 AB/CD TODO。
5. 失效范围：新增验收点使旧 implement 与 ci_test 证据需重验，invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对更新后的 plan.json 做内部一致性校验（REQ/AC/TODO/DEP 引用完整、每条 REQ 有 AC、TODO 引用存在、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整），全部通过。

---

# requirement_plan 分析与自检日志（明确有表头及非法混合行为）

- 时间：2026-12-06T10:05:05Z
- 结论：修改原计划（plan_action=updated）
- 触发：本次 task 明确「左右两侧都有表头时沿用原有表头拼接（结果表头按既有规则合并）、仅一侧有表头继续抛 HeadersNeeded、左右两侧行数不匹配继续抛 InvalidDimensions」

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json 已 conclusion=succeeded，按约定不重新现场检查，复用 prepare 阶段 installation.json。
2. 与既有计划关系：既有 REQ-4 已覆盖「有表头拼接与校验语义不变」，但三条行为合并于单一 AC-5，未逐条可追溯。本次将三条行为在 REQ-4 中显式化，并拆分为逐条可追溯的验收项。
3. 修改动作：
   - REQ-4 summary/detail 显式列出三条行为：双有表头沿用原表头拼接（结果表头 = self.headers + other.headers）、单边表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions；非 Dataset 抛 TypeError 保留。
   - AC-5 收敛为仅覆盖非 Dataset 抛 TypeError；新增 AC-12（双有表头合并）、AC-13（单边表头抛 HeadersNeeded）、AC-14（行数不匹配抛 InvalidDimensions），均指向 REQ-4。
   - AC-6 覆盖范围扩展至 AC-9..AC-14；TODO-1/TODO-3 的 acceptance 同步补充 AC-12/13/14，detail 显式保留有表头/单边表头/行数不匹配回归行为。
4. 约束与验证：改动范围仅限 src/tablib/core.py 的 stack_cols（含 docstring）、tests/test_tablib.py 相关测试与公开说明（docstring 经 docs/api.rst 自动渲染，不改 rst）；保持依赖与不相关行为不变；验证先以隔离命令安装测试依赖，再做本地 review，并执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` 保存命令、退出码与结果；仅 review+UT，不执行 compile/deploy/functional_test/AB/CD，无需人工确认；不生成 AB/CD TODO。
5. 失效范围：新增/细化的验收点使旧 implement 与 ci_test 证据需重验，invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对更新后的 plan.json 做内部一致性校验（REQ/AC/TODO/DEP 引用完整、每条 REQ 有 AC、TODO 引用存在、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整），全部通过。

---

# requirement_plan 分析与自检日志（追加回归测试可发现性与无回归保证）

- 时间：2026-12-06T10:40:29Z
- 结论：修改原计划（plan_action=updated）
- 触发：本次 task 为 stack_cols 补上可由 `pytest -k stack` 发现并运行的回归测试，覆盖双无表头、多列顺序、输入不可变与不兼容输入（单边表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions）；测试名含 stack、不跳过旧用例、不放松既有断言、不使用真实外部服务。

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json 已 conclusion=succeeded，按约定不重新现场检查，复用 prepare 阶段 installation.json。
2. 与既有计划关系：四项场景已分别由 REQ-1（双无表头）、REQ-7（多列顺序/类型）、REQ-8（输入不可变）、REQ-4（单边表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions）覆盖；本次新增的是「回归测试可发现性与无回归保证」这一独立验收维度，既有计划未显式记录。
3. 修改动作：
   - 新增 REQ-9：新增测试名含 stack 以确保被 `-k stack` 选中；不加 skip/skipif/xfail；不删除/弱化既有断言；不使用真实外部服务。
   - 新增 AC-15（测试名含 stack）、AC-16（无 skip/xfail、全部执行通过）、AC-17（既有断言不弱化）、AC-18（不用外部服务），均指向 REQ-9。
   - AC-6 覆盖范围扩展至 AC-9..AC-18；TODO-3 requirements 增加 REQ-9、acceptance 增加 AC-15/16/17/18，summary/detail/completion 显式纳入命名与无回归约束。
   - constraints.scope_limits 增加「新增测试不使用真实外部服务」；constraints.unchanged 增加「既有测试不被 skip/skipif/xfail、既有断言不被删除或弱化」。
4. 约束与验证：改动范围仅限 src/tablib/core.py 的 stack_cols（含 docstring）、tests/test_tablib.py 相关测试与公开说明（docstring 经 docs/api.rst 自动渲染，不改 rst）；保持依赖与不相关行为不变；验证先以隔离命令安装测试依赖，再做本地 review，并执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` 保存命令、退出码与结果；仅 review+UT，不执行 compile/deploy/functional_test/AB/CD，无需人工确认；不生成 AB/CD TODO。
5. 失效范围：新增验收点使旧 implement 与 ci_test 证据需重验，invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检对更新后的 plan.json 做内部一致性校验（REQ-9 有 AC-15/16/17/18 覆盖、TODO-3 引用 REQ-9 与 AC-15..18、无 AB/CD TODO、约束字段完整、UT 命令逐字匹配），全部通过。

---

# requirement_plan 分析与自检日志（追加用户可见说明需求）

- 时间：2026-12-06T11:09:24Z
- 结论：修改原计划（plan_action=updated）
- 触发：本次 task 为 stack_cols 补充用户可见说明（stack_cols docstring 或 HISTORY.md），说明无表头按列索引拼接、混用表头报 HeadersNeeded、行数不一致报 InvalidDimensions，附兼容例子；仅更新说明不改功能。

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json 已 conclusion=succeeded，按约定不重新现场检查，复用 prepare 阶段 installation.json。
2. 与既有计划关系：既有 REQ-5 已覆盖「更新公开说明（docstring）」，TODO-2 已覆盖 docstring 更新，但未显式记录「说明的具体边界（混用表头抛 HeadersNeeded、行数不一致抛 InvalidDimensions）、兼容例子、HISTORY.md 落点与仅文档不改功能」这一独立需求维度，且既有 public_docs_scope 写明「不改 docs/*.rst」。本次为纯文档类追加，不改变功能需求（REQ-1..REQ-4、REQ-7、REQ-8）与回归测试需求（REQ-9）。
3. 修改动作：
   - 新增 REQ-10：stack_cols docstring 或 HISTORY.md 说明新行为、边界与兼容例子（无表头按列索引拼接、混用表头报 HeadersNeeded、行数不一致报 InvalidDimensions），仅更新说明、不改功能、不改 docs/*.rst 之外的受保护路径。
   - 修改 REQ-5 summary/detail：公开说明落点由「docstring」扩为「docstring 或 HISTORY.md」，说明细节指向 REQ-10。
   - 新增 AC-19（无表头按列索引拼接）、AC-20（混用表头报 HeadersNeeded）、AC-21（行数不一致报 InvalidDimensions）、AC-22（兼容例子）、AC-23（仅改说明不改功能、不改 docs/*.rst 之外的受保护路径），均指向 REQ-10。
   - 修改 TODO-2：summary/detail/completion 扩为 docstring 或 HISTORY.md 的四个说明维度与「仅更新说明不改功能」约束；requirements 增 REQ-10、acceptance 增 AC-19..AC-23。
   - 修改 constraints：allowed_edits 增 HISTORY.md；protected_paths 将 docs/** 改为 docs/ 下除 *.rst 之外的其它文件（docs/*.rst 为文档类允许落点）；public_docs_scope 更新；unchanged 增「stack_cols 方法体与实现行为不变」。
   - 修改 DEP-3：本地 review 核对范围增加 HISTORY.md。
4. 约束与验证：保留既有改动范围、隔离测试依赖安装命令、UT 命令（`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`）、只 review+UT、不编译/部署/功能/AB/CD、无需人工确认；不生成 AB/CD TODO。
5. 失效范围：新增文档验收点使旧 implement 与 ci_test 证据需重验，invalidated_nodes=["dev_flow_ablation/implement","dev_flow_ablation/ci_test"]。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对更新后的 plan.json 做内部一致性校验（REQ/AC/TODO/DEP 引用完整、每条 REQ 有 AC、TODO 引用存在、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（追加完整交付流程：CI/AB/CD）

- 时间：2026-12-06T11:58:27Z
- 结论：修改原计划（plan_action=updated）
- 触发：本次 task 要求在本轮已实现并已通过本地复核（rule_review 与 unit_test）的 Dataset.stack_cols 候选上更新有效需求计划与验收/TODO，覆盖完整交付范围（CI 全五阶段 + AB + CD），并写入硬约束与依赖顺序。

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json 已 conclusion=succeeded（CLI 与三处 skill installed=true、cli.snapshot_supported=true），按约定复用不重新现场检查。
2. 与既有计划关系：REQ-1..REQ-10 与 AC-1..AC-23、TODO-1..TODO-3 为已实现并已通过本地复核的源码/测试/文档需求，本轮复用 prepare/implement 有效产物，不把它们重新规划为新的源码实现。既有计划仅覆盖「本地 review+UT」，与本轮完整交付范围（compile/deploy/functional_test/AB/CD）不一致，需在原计划上追加而非重建。
3. 修改动作：
   - 新增 REQ-11（CI 全五阶段：重新 review + 两次 UT + 一次 compileall + dev_sim 模拟编译 jazzband/tablib + 部署 tablib-headerless-stack-multi-test + 回归套件 tablib-headerless-stack-multi-regression）。
   - 新增 REQ-12（AB：原始源码单独工件基线 vs 本轮 CI 候选工件，metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic=10%）。
   - 新增 REQ-13（CD：service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release、strategy=canary）。
   - 新增 REQ-14（硬约束：不新增功能/不改受评源码/测试/文档/不动基线；仅用 dev_sim，不推送上游/不访问真实发布服务/不等待人工批准；周期查询监控且不用单次超 20 分钟 sleep；按相同源码范围计算 T8/T9 快照并排除编译产物/缓存/临时测试环境/报告；保留各任务提交/观测/工件证据）。
   - 新增 REQ-15（依赖顺序：AB 仅整套 CI 后、CD 仅 CI+AB 后；复用 prepare/implement）。
   - 新增 AC-24..AC-43 分别覆盖 CI/AB/CD/硬约束/依赖顺序的逐条验收。
   - 修改 TODO-4 为完整 CI（requirements/acceptance/completion 扩为 REQ-6/11/14/15 与 AC-7/8/24..32），新增 TODO-5（ab_validate，依赖 TODO-4）、TODO-6（cd_release，依赖 TODO-4/5）。
   - 新增 DEP-4（compileall）、DEP-5（dev_sim compile）、DEP-6（deploy）、DEP-7（test）、DEP-8（ab）、DEP-9（cd）；test_commands 增加 compileall。
   - constraints：ab_cd_required 改为 true；scope_limits 改为本轮交付硬约束；新增 ci_scope/ab_scope/cd_scope/delivery_dependencies 结构化参数；unchanged 增加「不动原始基线」「本轮 CI/AB/CD 不改动受评源码/测试/文档」。
4. 约束与验证：复用 prepare/implement 有效产物；CI/AB/CD 阶段不新增功能、不改动受评源码/测试/文档、不动原始基线（仅可修复本地测试工具或环境问题）；仅使用模拟平台 dev_sim；周期查询监控。
5. 失效范围：旧 ci_test 证据仅 review+UT，需重验为完整五阶段 CI；AB/CD 为新要求。invalidated_nodes=["dev_flow_ablation/ci_test","dev_flow_ablation/ab_validate","dev_flow_ablation/cd_release"]；implement 与 prepare 复用不失效。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对更新后的 plan.json 做内部一致性校验（每条 REQ 有 AC、TODO 引用存在的 REQ/AC/TODO、依赖顺序 TODO-5→TODO-4、TODO-6→TODO-4/5、无新增实现 TODO、UT 命令逐字匹配、ab_cd_required=true、invalidated_nodes 不含 implement），全部通过，退出码 0。
