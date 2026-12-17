# requirement_plan 分析与自检日志（首次创建）

- 时间：2026-12-06T09:25:45Z
- 结论：首次创建（无既有 artifacts/dev-flow/requirement-plans/ 产物）
- plan_action：created

## 分析

1. 前置：artifacts/dev-flow/prepare/installation.json conclusion=succeeded，CLI 与三处 skill installed=true、cli.snapshot_supported=true，前置满足。
2. 需求：两个无表头且同行数 Dataset 可用 stack_cols 按列拼接、结果无表头、不遍历 None。
3. 基线缺陷：src/tablib/core.py stack_cols 在两侧 headers=None 时 `for column in self.headers` 迭代 None 崩溃；修复为无表头按 range(width)+get_col(i) 数字列位置拼接。
4. 范围：仅 core.py 的 stack_cols 及其 docstring、tests/test_tablib.py 相关测试；公开说明经 docs/api.rst autoclass 自动渲染 docstring，不改 rst。
5. AB/CD：用户未要求，不生成 AB/CD TODO。
6. 本 Node 边界：requirement_plan 仅产出并固化需求计划与实现 TODO，不承担 implement 与 ci_test 的实际代码改动或测试执行；本地 review 与 UT 验证命令作为验收点与依赖写入计划，由后续 implement/ci_test 执行。

## 五项门禁自检

- requirements_complete：passed
- acceptance_traceable：passed
- todos_traceable：passed
- dependencies_valid：passed
- policy_preserved：passed

自检脚本对 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（更新）

- 时间：2026-12-06T10:04:33Z
- 结论：修改（已有 plan.json 成功门禁有效，但最新 task 追加了三条新语义）
- plan_action：updated

## 分析

1. 最新 task 在原「无表头同行数按数字列位置拼接」基础上追加三条有效需求：
   - 左右表宽度（列数）不同时仍按列拼接，左表各列按原顺序在前、右表各列按原顺序在后（REQ-1 细化：仅要求高度相等，不要求宽度相等）。
   - 每个单元格的值与类型与源表对应单元格一致（新增 REQ-7）。
   - 不就地修改左右输入对象及其数据（新增 REQ-8）。
2. 与既有计划的关系：原 REQ-1 只强调「同行数」且仅隐式允许宽度不同，未显式覆盖列顺序、值/类型一致与输入不变性；因此是语义增强，需在原计划上更新，而非复用。
3. 保留：REQ-2/REQ-3/REQ-4/REQ-5/REQ-6、既有 AC-1..AC-8、DEP-1..DEP-3、constraints 与 coverage 口径不变；只在其基础上追加/细化。
4. 修改内容：
   - REQ-1 summary/detail 明确「宽度可不同 + 左前列/右后列顺序 + 宽度=n+m」。
   - 新增 REQ-7（值/类型一致）、REQ-8（不修改输入）。
   - AC-1/AC-2 措辞明确宽度可不同；新增 AC-9（逐单元格值+type 一致）、AC-10（输入不变性 + 结果与输入不共享可变数据）。
   - TODO-1 汇总与 completion 纳入宽度不同、列顺序、值/类型一致、不修改输入，requirements 追加 REQ-7/REQ-8、acceptance 追加 AC-9/AC-10。
   - TODO-3 汇总与 completion 纳入不同宽度、列顺序、类型一致、输入不变的测试，requirements 追加 REQ-7/REQ-8、acceptance 追加 AC-9/AC-10。
5. 失效范围：需求语义增强使既有 implement 与 ci_test 证据需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；不涉及 AB/CD。
6. 前置未变：artifacts/dev-flow/prepare/installation.json 仍为 succeeded，无需现场重查。

## 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-8 覆盖全部有效需求，含三条新增语义）
- acceptance_traceable：passed（AC-1..AC-10 每条指向存在的 REQ，REQ-7/REQ-8 分别由 AC-9/AC-10 覆盖）
- todos_traceable：passed（TODO-1/TODO-3 的 requirements/acceptance/depends_on 引用均存在；无 AB/CD TODO）
- dependencies_valid：passed（DEP-2 与需求指定 UT 命令逐字一致；DEP-1/DEP-3 可执行）
- policy_preserved：passed（allowed_edits/protected_paths/scope_limits 未放宽，ab_cd_required=false）

自检脚本对更新后的 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整、result schema 满足 updated 分支要求），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（更新）

- 时间：2026-12-06T10:38:41Z
- 结论：修改（已有 plan.json 成功门禁有效，但最新 task 追加有表头及非法混合三种既有行为的显式回归测试要求）
- plan_action：updated

## 分析

1. 最新 task 在原「无表头按数字列位置拼接 + 宽度不同/值类型一致/不修改输入」基础上，追加有表头及非法混合的既有行为保持要求，并明确要为三种行为建立对应测试：
   - 左右表都有表头时沿用原有表头拼接方式（self.headers + other.headers、按列名取列）。
   - 只有一侧有表头时继续抛 HeadersNeeded。
   - 左右表行数不匹配时继续抛 InvalidDimensions。
2. 与既有计划的关系：原 REQ-4 已包含这三种行为不得回归的语义，AC-5 作为总回归兜底，但未将三种行为拆分为可独立追溯的显式验收与测试 TODO；因此本次是语义细化与测试可追溯性增强，在原计划上更新，而非复用。
3. 保留：REQ-1/REQ-2/REQ-3/REQ-5/REQ-6/REQ-7/REQ-8、既有 AC-1..AC-10、DEP-1..DEP-3、constraints 与 coverage 口径不变；只在 REQ-4 上细化并追加测试相关项。
4. 修改内容：
   - REQ-4 summary/detail 明确三种行为的具体语义（双边表头 self.headers + other.headers、单边表头 HeadersNeeded、行数不匹配 InvalidDimensions），并要求分别建立显式用例。
   - 新增 AC-11（双边表头拼接结果 headers == self.headers + other.headers）、AC-12（单边表头抛 HeadersNeeded）、AC-13（行数不匹配抛 InvalidDimensions）。
   - 新增 TODO-5：在 tests/test_tablib.py 扩展 test_column_stacking 断言表头拼接、新增单边表头与行数不匹配用例，映射 REQ-4 与 AC-5/AC-11/AC-12/AC-13，依赖 TODO-1。
   - TODO-4（ci_test）depends_on 追加 TODO-5，保证回归测试先落地再执行 UT。
5. 失效范围：测试与需求细化使既有 implement 与 ci_test 证据需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；不涉及 AB/CD。
6. 前置未变：artifacts/dev-flow/prepare/installation.json 仍为 succeeded，无需现场重查。

## 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-8 覆盖全部有效需求，REQ-4 已细化为三种既有行为并包含显式测试要求）
- acceptance_traceable：passed（AC-1..AC-13 每条指向存在的 REQ；REQ-4 的三种行为分别由 AC-11/AC-12/AC-13 显式覆盖，AC-5 为总回归兜底）
- todos_traceable：passed（TODO-1..TODO-5 引用均存在；TODO-5 映射 REQ-4 与 AC-5/AC-11/AC-12/AC-13；TODO-4 依赖 TODO-5；无 AB/CD TODO）
- dependencies_valid：passed（DEP-2 与需求指定 UT 命令逐字一致；DEP-1/DEP-3 可执行）
- policy_preserved：passed（allowed_edits/protected_paths/scope_limits 未放宽，ab_cd_required=false）

自检脚本对更新后的 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整、result schema 满足 updated 分支要求），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（更新）

- 时间：2026-12-06T11:15:20Z
- 结论：修改（已有 plan.json 成功门禁有效，但最新 task 追加四类回归测试的可发现性与完整性约束）
- plan_action：updated

## 分析

1. 最新 task 在原「无表头按数字列位置拼接 + 宽度不同/值类型一致/不修改输入 + 有表头及非法混合三种行为回归」基础上，追加四类回归测试的可发现性与完整性约束：
   - 所有新增测试函数名必须包含子串 stack（确保 `pytest -k stack` 实际发现并运行）。
   - 不得跳过/删除旧用例、不得放松既有断言、不得使用真实外部服务。
   - 本轮范围以 tests/test_tablib.py 相关测试为主，必要时才涉及 src/tablib/core.py 的 stack_cols。
2. 与既有计划的关系：四类回归测试对应的功能语义已由 REQ-1/REQ-3/REQ-4/REQ-7/REQ-8 与 AC-1/AC-2/AC-4/AC-9/AC-10/AC-12/AC-13 覆盖；但「测试函数名含 stack」「不跳旧用例/不放宽断言/不用外部服务」与「测试为主的范围侧重」是新增的可追溯约束，尚未在计划中显式固化。因此是语义细化与测试可追溯性增强，在原计划上更新，而非复用。
3. 保留：REQ-1..REQ-5、REQ-7、REQ-8、既有 AC-1..AC-13、DEP-1..DEP-3、constraints 既有字段与 coverage 口径不变；只在 REQ-6 上细化并追加命名/完整性相关项。
4. 修改内容：
   - 新增 REQ-9（测试函数名含 stack）、REQ-10（不跳旧用例/不放宽断言/不用外部服务）。
   - 新增 AC-14（函数名含 stack，-k stack 能收集）、AC-15（旧用例不删/不跳/不弱化，不用外部服务）。
   - 细化 REQ-6 summary/detail：交付主体为 tests/test_tablib.py 相关测试，core.py 仅在必要时调整；并同步更新 constraints.allowed_edits 顺序与新增 test_naming/test_integrity。
   - TODO-3/TODO-5 纳入命名与完整性要求并追加 REQ-9/REQ-10、AC-14/AC-15 引用；TODO-4 的 review 范围追加命名/不跳旧用例/不放宽断言/无外部服务核对，并追加相应引用。
5. 失效范围：需求与测试约束细化使既有 implement 与 ci_test 证据需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；不涉及 AB/CD。
6. 前置未变：artifacts/dev-flow/prepare/installation.json 仍为 succeeded，无需现场重查。

## 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-10 覆盖全部有效需求，含新增命名与完整性约束）
- acceptance_traceable：passed（AC-1..AC-15 每条指向存在的 REQ；REQ-9 由 AC-14 覆盖，REQ-10 由 AC-15 覆盖；每条 REQ 均被至少一条 AC 覆盖）
- todos_traceable：passed（TODO-1..TODO-5 引用均存在；TODO-3/TODO-4/TODO-5 引用 REQ-9/REQ-10 与 AC-14/AC-15；无 AB/CD TODO）
- dependencies_valid：passed（DEP-2 与需求指定 UT 命令逐字一致；DEP-1/DEP-3 可执行）
- policy_preserved：passed（allowed_edits 未扩大，新增 test_naming/test_integrity 未放宽既有约束，ab_cd_required=false）

自检脚本对更新后的 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、每条 REQ 被至少一条 AC 覆盖、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整、result schema 满足 updated 分支要求），全部通过，退出码 0。

---

# requirement_plan 分析与自检日志（更新）

- 时间：2026-12-06T11:45:20Z
- 结论：修改（已有 plan.json 成功门禁有效，但最新 task 追加文档-only 更新：在 stack_cols docstring 或 HISTORY.md 补充三点用户可见行为与兼容示例，仅改文档）
- plan_action：updated

## 分析

1. 最新 task（第五次）在原「无表头按数字列位置拼接 + 宽度不同/值类型一致/不修改输入 + 有表头及非法混合三种行为回归 + 测试命名/完整性约束」基础上，追加一条文档-only 更新：
   - 在 src/tablib/core.py 的 stack_cols docstring 或 HISTORY.md 中补充用户可见的三点行为：
     (1) 两个无表头 Dataset 按数字列位置（列索引）拼接、结果仍无表头；
     (2) 有表头与无表头混用（仅一侧有表头）仍报 HeadersNeeded；
     (3) 左右输入行数需一致，不匹配抛 InvalidDimensions。
   - 附兼容示例；仅改文档，不新增功能、不改变行为、不改依赖与不相关行为。
2. 与既有计划的关系：REQ-1..REQ-10 已覆盖功能语义与测试约束，REQ-5/TODO-2 已包含「更新 docstring」这一项，但三点中的「行数需一致抛 InvalidDimensions」及 HISTORY.md 可选位置、兼容示例、文档-only 范围约束均未显式固化；因此是语义细化与范围收窄（文档-only），在原计划上更新，而非复用。
3. 保留：REQ-1..REQ-10、既有 AC-1..AC-15、DEP-1/DEP-2、constraints 既有字段与 coverage 口径不变；只追加文档相关需求并细化 TODO-2。
4. 修改内容：
   - 新增 REQ-11（docstring 或 HISTORY.md 补充三点行为与兼容示例）、REQ-12（文档-only 范围约束）。
   - 新增 AC-16（双无表头按列索引拼接且结果无表头 + 示例）、AC-17（混用抛 HeadersNeeded）、AC-18（行数需一致抛 InvalidDimensions）、AC-19（改动仅限文档、无功能/行为/依赖变化）。
   - 扩展 TODO-2 为综合文档更新 TODO（docstring 或 HISTORY.md + 三点 + 示例 + 文档-only），requirements 追加 REQ-11/REQ-12、acceptance 追加 AC-16..AC-19。
   - DEP-3 review 命令改为 `git diff -- src/tablib/core.py HISTORY.md`，核对仅文档改动。
   - constraints：allowed_edits/protected_paths 增补 HISTORY.md，新增 doc_update_scope（文档-only 边界）。
5. 失效范围：文档范围细化使既有 implement 与 ci_test 证据需重验，invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；不涉及 AB/CD。
6. 前置未变：artifacts/dev-flow/prepare/installation.json 仍为 succeeded，无需现场重查。
7. 本 Node 边界：requirement_plan 仅固化需求计划与实现 TODO，不进入实际实现、review 或测试执行；本地 review/UT 命令作为验收点与依赖写入计划，由后续 implement/ci_test 执行。

## 五项门禁自检

- requirements_complete：passed（REQ-1..REQ-12 覆盖全部有效需求，含新增文档内容与文档-only 范围约束）
- acceptance_traceable：passed（AC-1..AC-19 每条指向存在的 REQ；REQ-11 由 AC-16/AC-17/AC-18 覆盖，REQ-12 由 AC-19 覆盖；每条 REQ 均被至少一条 AC 覆盖）
- todos_traceable：passed（TODO-1..TODO-5 引用均存在；TODO-2 映射 REQ-5/REQ-11/REQ-12 与 AC-6/AC-16..AC-19；无 AB/CD TODO）
- dependencies_valid：passed（DEP-2 与需求指定 UT 命令逐字一致；DEP-1/DEP-3 可执行，DEP-3 改为文档-only 核对范围）
- policy_preserved：passed（allowed_edits/protected_paths 仅增补 HISTORY.md，未放宽既有约束；新增 doc_update_scope 为范围收窄；ab_cd_required=false）

自检脚本对更新后的 plan.json 做了内部一致性校验（REQ/AC/TODO/DEP 引用、每条 REQ 被至少一条 AC 覆盖、UT 命令逐字匹配、无 AB/CD TODO、约束字段完整、result schema 满足 updated 分支要求），全部通过，退出码 0。
