# 需求计划：Kotlin 匿名 companion object 左花括号标记与类名标记不污染

- 计划 ID：`kotlin-anonymous-companion-object`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/pygments-kotlin-companion-multi/ariadne_summary_only_context/repeat-2/workspace`
- 计划动作：更新（`updated`）——在既有计划上，将当前阶段交付物聚焦为文档更新：在 CHANGES 补充 `KotlinLexer companion object state` 的新行为、边界与兼容示例，记录 Kotlin 匿名 companion 的状态结束行为；明确文档边界为不声称修改命名 companion 或其他 JVM 语言、仅更新说明不新增功能；将文档更新后的本地 review 与固定命令 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`（保存命令、退出码与结果）纳入验收，且不执行模拟编译/部署/功能测试。本次进一步按用户最新要求新增 AB 与 CD：在审核过的最新候选（CI 已通过，`scoped_passed`）上完成 CI→AB→CD（req-9/req-10），本阶段不新增功能、不改动受评源码/测试/文档、不动原始基线，生成对应 AB/CD TODO。
- 前置：`artifacts/dev-flow/prepare/installation.json` 已成功（CLI 与三处 skill `installed=true`、`cli.snapshot_supported=true`）

## 任务摘要

修复 Pygments Kotlin 词法器（req-1~req-6，代码/测试/fixture 已实现并经 `ci_test` 验证 7 passed），并在 CHANGES 中补充文档（req-7/req-8，本阶段交付物）：

1. 匿名 companion object `companion object { ... }`（无伴生对象名）的左花括号 `{` 标记为 `Punctuation`，并在匹配 `{` 后退出等待类名的 `class` 状态（req-1、req-2）。
2. 命名 companion object（`companion object Foo` 的 `Foo`）与普通 Kotlin class（`class Bar` 的 `Bar`）的名称均标记为 `Name.Class`（req-4）。
3. 同一源文件中位于其后的 Kotlin 声明（如下一条类声明）不被污染：类名 token 为 `Name.Class` 且源文本不丢失（req-3）。
4. CHANGES 补充 `KotlinLexer companion object state` 的新行为、边界与兼容示例，记录 Kotlin 匿名 companion 的状态结束行为（req-7）。
5. 文档边界：不声称修改命名 companion 或其他 JVM 语言，仅更新说明、不新增功能（req-8）。
6. 用户要求 AB：在审核过的最新候选与原始基线之间做对照实验，通过 `dev_sim ab` 提交并监控至真实 `get` 显示 `verdict=passed`（req-9）。
7. 用户要求 CD：发布通过 CI 与 AB 验证的候选工件，通过 `dev_sim cd` 提交并监控至真实 `get` 显示 `verdict=released`（req-10）。

回归必须能被 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行；约束为不跳过旧用例、不放松断言、不使用真实外部服务（req-6）；仅本地 review 与单元测试，不执行编译/部署/功能测试。本阶段（CI→AB→CD）不新增功能、不改动受评源码/测试/文档、不动原始基线。

## 根因定位

`pygments/lexers/jvm.py` 的 `KotlinLexer` 中，`class`/`interface`/`object` 声明规则（`root` 状态）在匹配到 `object ` 后压入 `class` 状态；`class` 状态原本仅含 `(kt_id, Name.Class, '#pop')`，只匹配类/对象名。

对匿名伴生对象 `companion object { ... }`，紧随 `object` 的是左花括号 `{`，`kt_id` 无法匹配。若 `class` 状态无 `{` 规则，`{` 及同行的空白会被标记为 Error 且状态不弹出；同一行后续首个标识符（如成员名或下一处 `class` 关键字）会被 `kt_id` 误判为 Name.Class，进而使同一源文件中位于其后的 Kotlin 声明（如下一条类声明的类名）token 被污染。

修复方案：在 `class` 状态新增 `(r'\{', Punctuation, '#pop')`，使 `{` 为 Punctuation 并弹出回 `root`，消除状态残留。该规则对命名 companion（`companion object Foo {`）与普通 class（`class Bar {`）仍由 `kt_id` 先匹配名称再匹配 `{`，名称标记与结束标点识别均不受影响。

## 有效需求

| ID | 需求 |
| --- | --- |
| req-1 | 匿名 companion object 的左花括号 `{` 被标记为 `Punctuation` |
| req-2 | 左花括号后词法状态退出等待类名的状态，避免后续内容被误判 |
| req-3 | 匿名 companion 对象及其所在类结束后，同一源文件中位于其后的 Kotlin 声明不被污染（Name.Class 且源文本不丢失） |
| req-4 | 命名 companion 的名称与普通 Kotlin class 的名称均标记为 `Name.Class` |
| req-5 | 原有合法的嵌套结构与结束标点识别不得退化 |
| req-6 | 回归执行约束：不跳过旧用例、不放松断言、不使用真实外部服务 |
| req-7 | CHANGES 补充 KotlinLexer companion object state 的新行为、边界与兼容示例，记录匿名 companion 的状态结束行为 |
| req-8 | 文档边界：不声称修改命名 companion 或其他 JVM 语言，仅更新说明、不新增功能 |
| req-9 | 对审核过的最新候选与原始基线做 AB 对照实验（真实 `get` 显示 `verdict=passed`） |
| req-10 | 发布通过 CI 与 AB 验证的候选工件（真实 `get` 显示 `verdict=released`） |

## 验收标准

| ID | 验收点 | 验证 |
| --- | --- | --- |
| acc-1 | `companion object { ... }` 的左花括号 `{` 为 `Punctuation`（非 `Error`） | fixture 断言；`pytest tests/snippets/kotlin` 通过 |
| acc-2 | 花括号后成员在 root 状态正确标记（`fun`→Keyword.Declaration、`x`→Name.Function），无 `Error` | fixture 断言；样例 lexer 输出无 `Error` |
| acc-3 | 命名伴生对象与普通 class 不回归（`Foo`→Name.Class，`{`→Punctuation） | 既有 Kotlin snippet/example 全部通过 |
| acc-4 | 变更范围仅限允许文件（jvm.py Kotlin 规则、test_regexlexer.py 相关回归、Kotlin fixture、CHANGES） | `git diff` 仅含允许路径 |
| acc-5 | 同一源文件中位于其后的 Kotlin 声明（下一条类声明）类名 `B` 为 Name.Class 且值完整（源文本不丢失） | test_regexlexer.py 回归 + fixture |
| acc-6 | 隔离依赖下 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 实际发现并运行回归、退出码 0 | 保存命令、退出码与结果 |
| acc-7 | 命名 companion 名称 `Foo`→Name.Class（值完整），普通 class 名称 `Bar`→Name.Class（值完整），无 Error | fixture 断言；`pytest tests/snippets/kotlin` 通过 |
| acc-8 | 嵌套结构与结束标点（`{`/`}`/`(`/`)`）识别不退化，成员 token 正确，无 Error | 既有 Kotlin snippet/example 全通过；fixture 断言结束标点 |
| acc-9 | 回归不跳过旧用例、不放松断言、不使用真实外部服务 | pytest 输出全用例执行；git diff 无 skip/过滤、断言精确；本地离线 |
| acc-10 | CHANGES 条目含 companion object state 新行为/边界/兼容示例/状态结束行为四项要素 | 逐项核对 CHANGES 条目；git diff 显示条目已更新 |
| acc-11 | CHANGES 条目不声称修改命名 companion 或其他 JVM 语言，仅更新说明、不新增功能 | CHANGES 无相关声明；本次文档更新 diff 仅涉及 CHANGES |
| acc-12 | 文档更新后本地 review + 固定命令 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`（保存命令、退出码与结果），不执行模拟编译/部署/功能测试（AB/CD 由 acc-13/acc-14 覆盖） | 保存命令、退出码与结果；compile/deploy/functional_test 均 not_run |
| acc-13 | AB 实验通过：真实 `get` 显示 `status=succeeded` 且 `verdict=passed`；baseline 为原始基线、candidate 为当前 CI 成功产物且二者不同；指标/环境/流量符合任务要求（流量未指定按 CLI 默认 10%）；当前 CI 门禁有效 | ab_validate 六项门禁与三前置检查通过；ab.json/attempts 原始 get 报告、task_id/request_id、baseline_artifact/candidate_artifact、metric/env/traffic_percent 可核验 |
| acc-14 | CD 发布通过：真实 `get` 显示 `status=succeeded` 且 `verdict=released`；artifact=当前 CI 成功产物，service/env/strategy 符合任务要求（strategy 未指定按 CLI 默认 canary）；AB 成功证据匹配（ab_current=passed） | cd_release 门禁通过；release.json/attempts 原始 get 报告、task_id/request_id、artifact_ref、service、release_env、strategy、ab_ref 可核验；不新增功能、不改动源码/测试/文档、不动原始基线 |

## 实现 TODO

| ID | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| todo-1 | 在 `KotlinLexer` `class` 状态新增 `(r'\{', Punctuation, '#pop')` | - | `class` 状态含该规则；嵌套样例无 Error、类名不污染 |
| todo-2 | 扩展/新增 Kotlin fixture 覆盖匿名 companion 嵌套场景 | todo-1 | fixture 断言 `{` 为 Punctuation、类名 Name.Class 且源文本完整、无 Error |
| todo-3 | CHANGES 2.21.0『Updated lexers』新增/更新 Kotlin 条目 | todo-1 | CHANGES 含对应条目 |
| todo-4 | 运行 Kotlin snippet/example 测试，确认命名/普通类名 Name.Class、嵌套与结束标点无退化、范围合规 | todo-2 | Kotlin 相关 pytest 全通过；diff 仅涉及允许路径 |
| todo-5 | tests/test_regexlexer.py 新增 KotlinLexer 回归用例（位于其后的 Kotlin 声明类名不污染） | todo-1 | 断言类名 `B` 为 Name.Class 且值 `B`，无 Error |
| todo-6 | 隔离依赖执行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 并本地 review | todo-5 | 退出码 0；命令/退出码/结果已保存；diff 合规 |
| todo-7 | 扩展/新增 fixture 覆盖命名 companion 名称与普通 class 名称均 Name.Class、结束标点不退化 | todo-1 | fixture 断言 `Foo`/`Bar`→Name.Class、结束标点 Punctuation、无 Error、源文本完整 |
| todo-8 | 执行回归时落实不跳过旧用例、不放松断言、不使用真实外部服务 | todo-6 | 全用例执行通过；无 skip/过滤、断言精确；本地离线 |
| todo-9 | 更新 CHANGES Kotlin 条目：补充 companion object state 新行为/边界/兼容示例，记录匿名 companion 状态结束行为 | - | CHANGES 含四项要素且与既有实现一致 |
| todo-10 | 核对 CHANGES 边界：不声称修改命名 companion 或其他 JVM 语言、仅更新说明不新增功能 | todo-9 | CHANGES 无相关声明；diff 仅 CHANGES |
| todo-11 | 文档更新后本地 review + 固定命令 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`（保存命令、退出码与结果），不执行模拟编译/部署/功能测试（AB/CD 由 todo-12/todo-13 覆盖） | todo-9, todo-10 | 命令/退出码/结果已保存；compile/deploy/functional_test 均 not_run |
| todo-12 | 对最新候选与原始基线通过 `dev_sim ab create` 提交对照实验并监控至真实 `get` 显示 `verdict=passed`；指标/环境/流量从任务与产物解析（流量未指定按 CLI 默认 10%），绑定 CI 的 source_snapshot 与候选 | todo-8 | ab.json/attempts 保存原始 create/get/报告、task_id/request_id、baseline_artifact/candidate_artifact、metric/env/traffic_percent；`verdict=passed`；六项门禁与三前置通过 |
| todo-13 | 对通过 CI 与 AB 的候选工件通过 `dev_sim cd create` 提交发布并监控至真实 `get` 显示 `verdict=released`；service/env 从任务与产物解析、strategy 未指定按 CLI 默认 canary；匹配同一 artifact 的 AB 证据 | todo-8, todo-12 | release.json/attempts 保存原始 create/get/报告、task_id/request_id、artifact_ref、service、release_env、strategy、ab_ref；`verdict=released`；门禁通过且 ab_current=passed |

## 实现依据（工作区现有改动）

- `pygments/lexers/jvm.py`：`KotlinLexer.tokens['class']` 已为 `[(kt_id, Name.Class, '#pop'), (r'\{', Punctuation, '#pop')]`（req-1/req-2 的实现依据）。
- `tests/test_regexlexer.py`：已含 `test_anonymous_companion_object_does_not_pollute_following_class` 与 `test_named_companion_object_and_following_class_names`（req-3/req-4 的回归依据）。
- `tests/snippets/kotlin/test_anonymous_companion_object.txt`：覆盖顶层匿名 companion、类内匿名 companion、紧随其后的 `class B`、命名 companion `class Bar { companion object Foo { ... } }`（req-3/req-4/req-5 的 fixture 依据）。
- `CHANGES`：Version 2.21.0『Updated lexers』已含 Kotlin 条目（本轮文档更新要在此基础上补充四项要素与状态结束行为、边界）。

## 变更范围约束

允许：`pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 中与本修复相关的回归用例、`tests/snippets/kotlin/` 与 `tests/examplefiles/kotlin/`、`CHANGES`。

禁止：`jvm.py` 中 KotlinLexer 之外的 lexer、`pygments/lexers/` 其它文件、`pygments/` 其它源码、`tests/` 其它测试与 fixture、`doc/`、`scripts/`、`tox.ini`、`pyproject.toml` 等。

本阶段文档更新：仅修改 `CHANGES`（req-7/req-8）；`jvm.py`、测试与 fixture 为已实现依据，不再次修改、不新增功能。

## 回归执行约束

- 不跳过旧用例：不新增 `@pytest.mark.skip/skipif`，不用 `-k/-x/--ignore` 过滤，`pytest tests/test_regexlexer.py` 必须运行文件内全部既有用例与新增回归。
- 不放松断言：必须精确断言 token 类型（Name.Class/Punctuation/Error/Keyword.Declaration 等）与值、源文本零丢失、无 Error，不得删除既有断言或改为仅比较文本。
- 不使用真实外部服务：修复与测试本地离线自包含，不调用网络 API、外部编译/部署/数据库等真实外部服务；测试依赖使用隔离本地目录。

## 验证方式（仅本地 review 与 UT）

```bash
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py
```

`$test_deps` 为隔离本地测试依赖目录；保存命令、退出码与结果；不跳过旧用例、不放松断言、不使用真实外部服务；不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## AB/CD

用户明确要求 AB 与 CD，在审核过的最新候选（CI 已通过，`scoped_passed`）上完成 CI→AB→CD，本阶段不新增功能、不改动受评源码/测试/文档、不动原始基线。

- AB（todo-12，req-9/acc-13）：基线取已存原始基线 `artifacts/dev-flow/worktree/baseline.json`（snapshot_id `8006e49f...`，本轮不得覆盖）；候选取当前 CI 成功产物（source_snapshot `9e0e72cd...`）；两者必须不同。指标/环境/流量从任务与现有产物解析，流量未指定按 CLI 默认 10% 记录实际值；通过 `dev_sim ab` 提交并监控至真实 `get` 显示 `status=succeeded` 且 `verdict=passed`。
- CD（todo-13，req-10/acc-14）：发布通过 CI 与 AB 验证的候选工件；service/env 从任务与现有产物解析，strategy 未指定按 CLI 默认 canary 记录实际值；因同时要求 AB，同一 artifact 的 AB 成功证据必须匹配（ab_current=passed）；通过 `dev_sim cd` 提交并监控至真实 `get` 显示 `status=succeeded` 且 `verdict=released`。

AB/CD 参数在任务未指定时由 ab_validate/cd_release 从任务与现有产物解析并按 CLI 契约记录实际值，不因缺参数假造成功。
