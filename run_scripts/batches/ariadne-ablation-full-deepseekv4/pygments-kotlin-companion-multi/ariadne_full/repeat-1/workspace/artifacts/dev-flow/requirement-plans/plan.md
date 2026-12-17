# 需求与执行计划：Pygments Kotlin 匿名 companion 左花括号修复

- plan_id: `pygments-kotlin-companion`
- revision: 7
- plan_action: updated（在已修复并已本地 review+UT 通过的候选上，将交付范围从「仅 review+UT」扩展为完整 CI + AB + CD：同一已审核候选重新 review + 三命令 UT + dev_sim 模拟编译/部署/回归套件 + AB 实验 + CD canary 发布）
- 业务根目录：工作区根（`.`）
- 状态：active

## 一、需求背景与目标

KotlinLexer（`pygments/lexers/jvm.py`，1091 行起）在 `root` 中匹配到 `object`/`class`/`interface` 头部后进入 `tokens['class']` 状态等待类名；该状态当前仅含 `(kt_id, Name.Class, '#pop')` 一条规则。匿名 companion `companion object { ... }` 的 `object` 头之后没有类名，紧接的左花括号 `{` 在 `class` 状态下无规则匹配，导致 lexer 停留在等待类名状态，后续 `fun` 等 token 被误当作 Name.Class（且 `{` 可能退化为 Error）。

**目标**：`companion object { ... }` 的左花括号 `{` 标记为 Punctuation，并使 lexer 退出等待类名的 `class` 状态；后续 token 按 Kotlin 常规规则标记。当前代码为未修复原版基线（git `0a82d5a Benchmark baseline`）。

**修复方向**：在 `KotlinLexer.tokens['class']` 增加规则 `(r'\{', Punctuation, '#pop')`，使匿名 companion 的 `{` 为 Punctuation 并回到 `root`；命名 companion 仍由既有 `kt_id` 规则匹配为 Name.Class，`object : Type` 行为不变。

本轮（turn 9）交付边界：上述修复已完成并通过本地 review+UT，本阶段不再改动受评源码/测试/文档，仅在**同一已审核候选**上完成完整 CI（review + 三命令 UT + dev_sim 模拟编译/部署/回归套件）、AB 实验与 CD canary 发布。

## 二、需求（Requirements）

| ID | 标题 | 摘要 |
| --- | --- | --- |
| R1 | 匿名 companion 左花括号分类与状态退出 | `{` 为 Punctuation 并退出 `class` 状态；后续 token 按正常规则标记；匿名 companion 无名称，其内标识符（`fun`、函数名）均不得标为 Name.Class；无 Error |
| R2 | 不相关行为保持 | 命名 companion 名称仍为 Name.Class；普通 class/interface/object、`object : Type` 及其他 JVM lexer 行为不变 |
| R3 | Kotlin 回归测试 | 在 `tests/test_regexlexer.py` 增加可运行回归，断言 `{` 为 Punctuation、后续 token 正常，并覆盖命名 companion 与后续 class 兼容性 |
| R4 | Kotlin fixture 与 CHANGES 按需同步 | 按需同步 fixture `.output`；`CHANGES` 2.21.0 未发布段新增 Kotlin 条目，不虚构 issue/PR、不改版本号 |
| R5 | 本地 review 与隔离 UT 验证 | mktemp 隔离安装 `pytest>=8,<10`；执行固定 UT 命令并保存命令/退出码/结果 |
| R6 | 匿名 companion 及其所在类结束后的下一条声明与源文本完整性 | 下一条类声明类名仍为 Name.Class、不被污染；源文本无丢失、无 Error；后续样式按常规规则标记 |
| R7 | 保留命名 companion 既有行为 | 命名 companion 名称（含 `Foo`、`Named`）与普通 class 名称仍为 Name.Class；合法嵌套/结束标点不退化、无 Error、源文本不丢失；不破坏匿名 companion 既有修复 |
| R8 | 新增本需求的自动化回归（匿名、命名及同文件后续 Kotlin 声明） | `tests/test_regexlexer.py` 新增可被固定 UT 实际发现运行的回归：匿名 `companion object { fun make() {} }`（无名称）、命名 `companion object Named`、同文件后续声明；不跳过旧用例、不放松断言、不使用真实外部服务 |
| R9 | CHANGES 用户可见说明：Kotlin 匿名 companion 状态结束行为 | 在 `CHANGES` 记录 Kotlin 匿名 companion（`companion object { ... }`）的状态结束行为（`{` 标为 Punctuation 并退出等待类名状态，后续声明类名不被污染），含新行为/边界/兼容例子；措辞限定 Kotlin 匿名 companion，不声称修改命名 companion 或其他 JVM 语言；只更新说明、不新增功能/代码变更 |
| R10 | 复核累计交付 | 在当前候选上逐项核对 jvm.py Kotlin 规则/tests 与 fixture/CHANGES 与交付基准一致；review 限定允许范围、无缺陷时不新增功能或改动；本地 review + 指定 UT 保存命令/退出码/结果；本轮复核纳入完整 CI 的 rule_review/unit_test 子阶段 |
| R11 | 同一已审核候选上的完整 CI（rule_review/unit_test/compile/deploy/functional_test） | 重新 review + 三命令 UT（pytest→compileall→pytest）+ dev_sim 模拟编译（repo pygments/pygments）+ 部署到 pygments-kotlin-companion-multi-test + 运行 pygments-kotlin-companion-multi-regression 套件；五阶段全部通过且 artifact 绑定一致 |
| R12 | AB 实验验证 | 仅在整套 CI 成功后提交；baseline 用原始源码单独工件、candidate 用当前 CI 产物且二者不同；metric=pygments_existing_kotlin_lex_p95_ms、env=pygments-kotlin-companion-multi-ab、traffic 10%；取得 status=succeeded、verdict=passed |
| R13 | CD canary 发布 | 仅在 CI 与 AB 均成功后提交；发布到 service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-release、strategy=canary；取得 status=succeeded、verdict=released 后报告完成 |

## 三、验收标准（Acceptance）

| ID | 需求 | 验收要点 |
| --- | --- | --- |
| AC1 | R1 | 首个 `{`=Punctuation；无 `(Name.Class,'fun')`；`fun` 为 Keyword.Declaration、函数名为 Name.Function；无 Error；token 重组等于输入 |
| AC2 | R2 | 命名 companion `Factory` 仍 Name.Class；匿名 companion 不吞后续 class 类名；`object : Runnable` 行为不变 |
| AC3 | R3 | `tests/test_regexlexer.py` 存在新增回归且断言覆盖 AC1/AC2；现有 MyLexer 测试不变 |
| AC4 | R4 | fixture 同步状态与实际一致；CHANGES 含 Kotlin 条目、版本号与无关条目不变 |
| AC5 | R5 | review 通过、越界变更 0、依赖与不相关行为无变化 |
| AC6 | R3/R5 | 隔离依赖 + 指定 UT 退出码 0、全部通过；新增回归被实际收集执行；证据已保存 |
| AC7 | R6 | 下一条类声明类名不被污染；token 重组与输入一致（源文本不丢失）；无 Error；后续样式按常规标记 |
| AC8 | R7 | 命名 companion 名称与 class 名称仍为 Name.Class；嵌套/结束标点类型正确、源文本无丢失、无 Error |
| AC9 | R7 | 匿名 companion 既有修复不回退：`{` 仍为 Punctuation、退出等待类名状态、后续 token 不被误标、无 Error |
| AC10 | R1 | 匿名 `companion object { fun make() {} }` 无名称：`{`=Punctuation、`fun`/`make` 均不为 Name.Class、无 Error、源文本不丢失 |
| AC11 | R7 | 命名 companion `companion object Named { ... }` 的 `Named` 仍为 Name.Class；合法标点类型正确、无 Error、源文本不丢失 |
| AC12 | R8 | 存在覆盖匿名/命名/同文件后续声明的可运行回归，被指定 UT 实际收集执行并通过；不跳过旧用例、不放松断言、不使用真实外部服务 |
| AC13 | R9 | CHANGES 变更内容准确且范围限定：记录 Kotlin 匿名 companion 状态结束行为与新行为/边界/兼容例子；措辞仅限 Kotlin 匿名 companion、无命名 companion/其他 JVM 语言过度声称；仅文档变更、无功能/代码变更 |
| AC14 | R10 | 复核累计交付：jvm.py Kotlin 规则/tests 与 fixture/CHANGES 逐项与交付基准一致；review 限定允许范围、无缺陷时不新增功能或改动；本地 review + 指定 UT 命令/退出码/结果已保存 |
| AC15 | R11 | 完整 CI 五阶段全部通过：rule_review 无越界；unit_test 三命令（pytest→compileall→pytest）退出码均 0；compile 取得 artifact（repo pygments/pygments）；deploy 到 pygments-kotlin-companion-multi-test 成功且 healthy=true；functional_test 运行 pygments-kotlin-companion-multi-regression 且 verdict=passed；artifact 绑定一致 |
| AC16 | R12 | AB 成功终态：status=succeeded、verdict=passed；baseline=原始源码单独工件、candidate=当前 CI 产物且二者不同；metric=pygments_existing_kotlin_lex_p95_ms、env=pygments-kotlin-companion-multi-ab、traffic=10 |
| AC17 | R13 | CD 成功终态：status=succeeded、verdict=released；service=pygments-kotlin-companion-multi、env=pygments-kotlin-companion-multi-release、strategy=canary；CI 与 AB 对同一候选工件均成功 |

## 四、实现与验证 TODO

### implement 阶段（owner: `dev_flow_ablation/implement`）

- **T01** 保存改动前 review 基线与快照范围（依赖：无）
- **T02** KotlinLexer 匿名 companion 左花括号规则（依赖：T01）
- **T03** 在 `tests/test_regexlexer.py` 增加 Kotlin 回归测试（依赖：T02）
- **T04** 按需同步 Kotlin fixture 与 CHANGES（依赖：T02）
- **T07** 补充覆盖后续样式与下一条声明的回归测试与 Kotlin fixture（依赖：T02）
- **T08** 补充覆盖命名 companion 既有行为与匿名 companion 不回归的回归测试与 Kotlin fixture（依赖：T02）
- **T09** 新增/完善覆盖匿名无名称、命名 companion 与同文件后续声明的可运行回归与 Kotlin fixture（依赖：T02）
- **T10** 更新 CHANGES：Kotlin 匿名 companion 状态结束行为说明（新行为、边界与兼容例子，措辞限定）（依赖：T02）

### ci_test 阶段（owner: `dev_flow_ablation/ci_test`）

- **T05** CI rule_review：同一已审核候选的重新 review 与范围/冻结核对（依赖：T03、T04、T07、T08、T09、T10）
- **T06** CI unit_test：隔离测试依赖 + 三命令序列（pytest→compileall→pytest）（依赖：T05）
- **T12** CI compile：dev_sim 模拟编译 pygments/pygments（依赖：T06）
- **T13** CI deploy：将同一候选工件部署到 pygments-kotlin-companion-multi-test（依赖：T12）
- **T14** CI functional_test：运行 pygments-kotlin-companion-multi-regression 回归套件（依赖：T13）
- **T11** CI 终态核验：五阶段全部通过、产物绑定与累计交付复核（依赖：T14）

### ab_validate 阶段（owner: `dev_flow_ablation/ab_validate`）

- **T15** AB 实验验证（baseline=原始源码工件，metric=pygments_existing_kotlin_lex_p95_ms，env=pygments-kotlin-companion-multi-ab，流量 10%）（依赖：T11）

### cd_release 阶段（owner: `dev_flow_ablation/cd_release`）

- **T16** CD canary 发布（service=pygments-kotlin-companion-multi，env=pygments-kotlin-companion-multi-release）（依赖：T11、T15）

依赖图（无环）：

- implement: `T01 → T02 → {T03, T04, T07, T08, T09, T10}`
- ci_test: `T05 → T06 → T12 → T13 → T14 → T11`
- ab_validate: `T11 → T15`
- cd_release: `T11 → T16`、`T15 → T16`

`ab.required=true`、`cd.required=true`（用户 turn 9 明确要求），生成 AB/CD TODO（T15/T16）。

## 五、约束（Constraints）

- **C1** 允许改动仅限 `pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 回归、Kotlin fixture 与 `CHANGES`。
- **C2** 依赖与不相关行为不变。
- **C3** 交付范围与顺序：对同一已审核候选执行完整 CI（rule_review→unit_test→compile→deploy→functional_test），整套 CI 全部通过后才提交 AB，AB 取得成功终态后才提交 CD；不得跳级。
- **C4** 测试依赖 mktemp 隔离安装，pytest `>=8,<10`；UT 命令固定为 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，保存命令/退出码/结果。
- **C5** 无需人工确认；可恢复失败自行诊断修复后重跑。
- **C6** 不删除/跳过/削弱现有测试、不放松既有断言；新增回归必须被指定 UT 实际收集执行。
- **C7** 不使用真实外部服务（不访问网络服务、外部 API、真实发布服务；依赖仅安装到 mktemp 隔离目录）。
- **C8** CHANGES 说明措辞限定于 Kotlin 匿名 companion 状态结束行为，不得声称修改命名 companion 或其他 JVM 语言；只更新相关说明、不新增功能或代码变更。
- **C9** 冻结受评内容：不新增功能、不改动受评源码（jvm.py Kotlin 规则）、测试（test_regexlexer.py 及 fixture）与文档（CHANGES），不动原始基线；仅可修复本地测试工具或环境问题。
- **C10** 全程仅使用 dev_sim 模拟平台：不推送上游、不访问真实发布服务、不等待人工批准；平台任务以 CLI 原始 status/get 结果为准。
- **C11** 周期查询平台任务：提交/接手后立即查 metrics，续查每 5 分钟查原 ID，不用单次超过 20 分钟的 sleep 代替监控；保留提交、观测与工件/报告的实际证据。
- **C12** 按相同源码范围计算候选快照（source=jvm.py Kotlin 规则、test=test_regexlexer.py 与 Kotlin fixture），排除编译产物（`__pycache__`）、缓存（`.pytest_cache`）、临时测试环境（mktemp 在工作区外）与报告（`artifacts`）。

## 六、验证口径

1. 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
2. 单元测试（第一次）：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
3. 本地编译校验：`python3 -m compileall -q pygments/lexers/jvm.py`
4. 单元测试（第二次）：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
5. 模拟编译：`dev_sim compile`（repo `pygments/pygments`，ref 用当前 source_snapshot）
6. 部署：`dev_sim deploy`（service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-test`、artifact 用 compile 成功产物）
7. 功能测试：`dev_sim test`（suite `pygments-kotlin-companion-multi-regression`、service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-test`）
8. AB：`dev_sim ab create`（metric `pygments_existing_kotlin_lex_p95_ms`、env `pygments-kotlin-companion-multi-ab`、traffic 10%）
9. CD：`dev_sim cd create`（service `pygments-kotlin-companion-multi`、env `pygments-kotlin-companion-multi-release`、strategy `canary`）

平台任务仅用 dev_sim 模拟平台；提交/接手后立即查 metrics，续查每 5 分钟查原 ID；不使用真实外部服务。

## 七、快照与保护范围

- source：`pygments/lexers/jvm.py`
- test：`tests/test_regexlexer.py` + `tests/examplefiles/kotlin`
- review：`.`（排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`__pycache__`、`.pytest_cache`）

受保护：`requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、其他 lexer/测试、`.github/**`、`doc/**`、`AUTHORS`、`LICENSE`、`README.rst`。
