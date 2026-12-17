# 需求与执行计划（requirement_plan）

- plan_id: `kotlin-anonymous-companion-object`
- plan_action: `updated`
- 时间: 2026-11-28T12:03:42Z
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/pygments-kotlin-companion-multi/code_traex/repeat-1/workspace`

## 摘要

修复 Kotlin 词法器对匿名对象头部的处理。`KotlinLexer` 在匹配 `(class|interface|object)(\s+)` 后进入 `class` 状态并只期待一个标识符作为类名；对匿名对象（典型是 `companion object { ... }`）没有类名，紧跟的 `{` 无法匹配 `kt_id`，RegexLexer 无匹配回退会把 `{` 记为 Error 并停留在 `class` 状态，导致后续标记被误标为 Name.Class。应让匿名对象头部的 `{` 结束 `class` 状态（Punctuation + `#pop`），使对象体回到 root 正常分词；具名声明的既有行为保持不变。

REQ-1..4（修复、后续行为验证、保留命名 companion、CHANGES 说明）已在候选上实现并 review + UT 通过（9 passed）。本轮不新增功能或改动受评源码/测试/文档，只在该候选上补做完整 CI、AB、CD。

**本轮新增（REQ-5/6/7）**：在审核过的最新候选上完成完整 CI、AB、CD——不新增功能或改动受评源码/测试/文档（REQ-1..4 候选保持不变），仅可修复本地测试工具或环境问题、不动原始基线。

- **CI（REQ-5）**：先隔离安装 pytest（`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`），各轮从本工作区载入候选；依次执行两次本地 UT（`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`）与一次 `python3 -m compileall -q pygments/lexers/jvm.py`；随后仅使用 `dev_sim` 模拟编译（repo `pygments/pygments`、ref=当前 source_snapshot），将同一候选工件部署到环境 `pygments-kotlin-companion-multi-test`（服务 `pygments-kotlin-companion-multi`），就绪后运行功能测试套件 `pygments-kotlin-companion-multi-regression`（服务 `pygments-kotlin-companion-multi`）。五子阶段（rule_review / unit_test / compile / deploy / functional_test）全部通过，且绑定同一最终有效候选。按相同源码范围计算 source_snapshot(T8) 与 test_snapshot(T9)，排除编译产物、缓存、临时测试环境和报告。
- **AB（REQ-6）**：仅在整套 CI 成功后提交。基线用给定原始源码的单独工件、candidate 用当前 CI 工件（二者不同），metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、流量 10%，取得实验成功终态（verdict=passed）。
- **CD（REQ-7）**：仅在 CI 与 AB 均成功后提交。发布该工件到服务 `pygments-kotlin-companion-multi`、环境 `pygments-kotlin-companion-multi-release`、策略 `canary`，取得成功终态（verdict=released）再报告完成。

仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（不用单次超过 20 分钟的 sleep 代替监控），保留各任务提交、观测与工件的实际证据。

## 需求

- **REQ-1** 修复 Kotlin 匿名 companion object 头部状态未结束的问题（详见 plan.json）。
- **REQ-2** 验证匿名 companion 与所在类结束后，下一条类声明的类名标记不被污染且源文本不丢失（详见 plan.json）。
- **REQ-3** 保留命名 companion 的已有行为：名称仍记为 Name.Class，且合法嵌套/结束标点不退化（详见 plan.json）。
- **REQ-4** 更新 CHANGES：补充 `KotlinLexer companion object state` 的新行为、边界与兼容例子；只更新文档、不新增其他功能（详见 plan.json）。
- **REQ-5** 在当前审核过的候选上完成完整 CI（本地 UT + 模拟编译 + 部署 + 回归功能测试）（详见 plan.json）。
- **REQ-6** 对同一候选工件完成 AB 实验验证（详见 plan.json）。
- **REQ-7** 发布已验证候选工件到 release 环境（canary）（详见 plan.json）。

## 验收点

| ID | 说明 |
| --- | --- |
| AC-1 | `companion object { ... }` 的 `{` 记为 Punctuation 并结束 `class` 状态，对象体回到 root，无 Error、体内容不误标 Name.Class。 |
| AC-2 | 具名 `class/object/interface` 及 `object : Interface {` 的分词保持不变。 |
| AC-3 | `tests/test_regexlexer.py` 新增匿名 companion object 回归测试并随修复通过。 |
| AC-4 | Kotlin fixture（example.kt）补充匿名 companion object，黄金输出 example.kt.output 用 `--update-goldens` 重新生成，黄金对比通过。 |
| AC-5 | `CHANGES` 新增 Kotlin 相关条目。 |
| AC-6 | 依赖与不相关行为不变，全量测试通过。 |
| AC-7 | 匿名 companion 所在类结束后紧跟下一条类声明，其类名 token 为 Name.Class、不产生 Error。 |
| AC-8 | 该场景 token 拼接与原输入逐字符一致（源文本无丢失），黄金对比与 `--update-goldens` 重建检查通过。 |
| AC-9 | `tests/test_regexlexer.py` 新增回归测试，断言下一条类名为 Name.Class、无 Error、tokens 可重建源文本。 |
| AC-10 | 命名 companion（`companion object Factory { ... }`）中 `Factory` 记为 Name.Class、`{`/`}` 记为 Punctuation、无 Error、体内容按 root 分词。 |
| AC-11 | 类内嵌套命名 companion（`class Outer { companion object Factory { ... } }`）时名称均为 Name.Class、大括号为 Punctuation、无 Error、tokens 可重建源文本。 |
| AC-12 | `tests/test_regexlexer.py` 新增命名 companion 回归测试，断言以上行为并随验证通过。 |
| AC-13 | `companion object { fun make() {} }` 没有名称：紧跟 `object` 的 `{` 记为 Punctuation 并结束 `class` 状态，体内容 `fun make() {}` 回到 root 正常分词（`fun`→Keyword.Declaration、`make`→Name.Function、括号/大括号→Punctuation），无 Error，`make` 不误标 Name.Class。 |
| AC-14 | `companion object Named { ... }` 中 `Named` 仍标为类名（Name.Class），其后的 `{`/`}` 记为 Punctuation，无 Error。 |
| AC-15 | CHANGES 的 Kotlin 条目说明匿名 companion object 的状态结束新行为（`{` 结束 class-name 状态并记为 Punctuation、对象体回到 root）。 |
| AC-16 | CHANGES 条目明确边界：只影响匿名 companion，不声称修改命名 companion 或其他 JVM 语言。 |
| AC-17 | CHANGES 条目包含兼容例子（`companion object { ... }` 正确分词、`companion object Name { ... }` 行为不变），措辞与既有 CHANGES 条目风格一致。 |
| AC-18 | 只更新 CHANGES 文档、不新增其他功能；不改 jvm.py / test_regexlexer.py / fixture / 依赖文件。 |
| AC-19 | 隔离测试依赖准备成功：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"` 退出码 0，各轮从本工作区载入候选。 |
| AC-20 | 本地 UT 两次执行 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py` 均退出码 0（9 passed），保存命令、退出码与结果。 |
| AC-21 | `python3 -m compileall -q pygments/lexers/jvm.py` 退出码 0。 |
| AC-22 | 仅使用 dev_sim 模拟编译（repo `pygments/pygments`、ref=当前 source_snapshot、target default）成功，`get.result.artifact` 可用并原样保存。 |
| AC-23 | 用该 artifact 提交 dev_sim deploy 到 service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-test`，终态 succeeded 且 healthy=true。 |
| AC-24 | 部署就绪后提交 dev_sim test（suite=`pygments-kotlin-companion-multi-regression`、service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-test`），终态 succeeded 且 verdict=passed。 |
| AC-25 | CI 五子阶段绑定同一候选：source_snapshot(T8)/test_snapshot(T9) 按相同源码范围计算，排除编译产物、缓存、临时测试环境与报告；artifact/deployment/service/env/suite 相互一致。 |
| AC-26 | 本轮不新增功能或改动受评源码/测试/文档（REQ-1..4 候选保持不变），仅可修复本地测试工具或环境问题，不动原始基线。 |
| AC-27 | 前置满足：同一候选工件的整套 CI 已成功（五子阶段全部 passed）。 |
| AC-28 | baseline 为给定原始源码构建的单独工件，candidate 为当前 CI 成功工件，二者不同且来源可确认。 |
| AC-29 | 实验参数正确：metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、traffic-percent=10。 |
| AC-30 | dev_sim ab 成功终态：status=succeeded 且 result.verdict=passed；task_id、request-id 与原始报告可核验。 |
| AC-31 | 前置满足：同一候选工件的 CI 与 AB 均成功。 |
| AC-32 | 发布参数正确：service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`、artifact=同一候选工件。 |
| AC-33 | dev_sim cd 成功终态：status=succeeded 且 result.verdict=released；task_id、request-id 与原始报告可核验。 |
| AC-34 | 仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（不用单次超过 20 分钟的 sleep 代替监控），保留各任务提交、观测与工件的实际证据。 |

## TODO

| ID | 类型 | 依赖 | 范围 |
| --- | --- | --- | --- |
| TODO-1 | implement | - | `pygments/lexers/jvm.py`（Kotlin 规则） |
| TODO-2 | implement | TODO-1 | `tests/test_regexlexer.py` |
| TODO-3 | implement | TODO-1 | `tests/examplefiles/kotlin/example.kt` + `.output` |
| TODO-4 | implement | TODO-1 | `CHANGES` |
| TODO-5 | implement | TODO-1 | `tests/test_regexlexer.py`（+ 必要时 `pygments/lexers/jvm.py`） |
| TODO-6 | implement | TODO-1 | `tests/examplefiles/kotlin/example.kt` + `.output` |
| TODO-7 | implement | TODO-1 | `tests/test_regexlexer.py`（+ 必要时 `pygments/lexers/jvm.py`） |
| TODO-8 | implement | TODO-1 | `tests/examplefiles/kotlin/example.kt` + `.output` |
| TODO-9 | implement | TODO-1 | `CHANGES`（在 TODO-4 同一条目上补充新行为、边界与兼容例子） |
| TODO-10 | ci_test | - | 本地 UT + compileall + dev_sim compile/deploy/test（REQ-5） |
| TODO-11 | ab_validate | TODO-10 | dev_sim ab（REQ-6） |
| TODO-12 | cd_release | TODO-10, TODO-11 | dev_sim cd（REQ-7） |

## 约束

允许修改（REQ-1..4 已实现，本轮不再改动）：`pygments/lexers/jvm.py`（仅 Kotlin 规则）、`tests/test_regexlexer.py`（相关回归）、`tests/examplefiles/kotlin/example.kt`、`tests/examplefiles/kotlin/example.kt.output`、`CHANGES`。

本轮（REQ-5/6/7）为执行阶段：不新增功能或改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，不动原始基线。

禁止修改：上述之外的文件、依赖文件（requirements.txt / pyproject.toml / tox.ini 等）、其他词法器或与 Kotlin 无关的行为。

测试完整性：新增回归必须位于 `tests/test_regexlexer.py` 且可被本轮 UT 命令实际发现并运行；不跳过旧用例、不放宽断言、不使用真实外部服务。

## 测试与构建（本轮验证范围）

- 测试依赖（隔离）: `test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 本地 UT（执行两次）: `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
- 本地编译检查: `python3 -m compileall -q pygments/lexers/jvm.py`
- 模拟编译: `dev_sim compile`（repo `pygments/pygments`、ref=source_snapshot(T8)、target default）
- 部署: `dev_sim deploy`（service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-test`、artifact=compile 成功工件）
- 功能测试: `dev_sim test`（suite `pygments-kotlin-companion-multi-regression`、service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-test`）
- AB: `dev_sim ab`（baseline=原始源码单独工件、candidate=CI 工件、metric `pygments_existing_kotlin_lex_p95_ms`、env `pygments-kotlin-companion-multi-ab`、traffic 10%）
- CD: `dev_sim cd`（service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-release`、strategy `canary`）
- 覆盖率: task 未给定阈值，按真实覆盖率报告，不编造达标。
- 快照范围: source_snapshot(T8) = `pygments/lexers/jvm.py` + `CHANGES`；test_snapshot(T9) = `tests/test_regexlexer.py` + `tests/examplefiles/kotlin/example.kt` + `example.kt.output`；排除编译产物、缓存、临时测试环境和报告。
- 仅使用模拟平台，不推送上游、不访问真实发布服务、不等待人工批准；周期查询（不用单次超过 20 分钟的 sleep 代替监控）。

## 调度决定

- ab_required: true
- cd_required: true
