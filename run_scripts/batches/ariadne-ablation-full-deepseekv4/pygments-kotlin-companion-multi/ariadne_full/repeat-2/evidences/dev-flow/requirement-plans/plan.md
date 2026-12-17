# 需求与执行计划：Pygments Kotlin 匿名 companion 左花括号修复 + CI/AB/CD 全流程

- plan_id: `pygments-kotlin-companion`
- revision: 4
- plan_action: updated（turn 9 将目标切换为在已审核候选上完成完整 CI、AB、CD；新增 R9/R10/R11、AC10-AC13、T09-T13，启用 AB/CD TODO，修订 R5、C3/C4、T05/T06，新增 C7-C12）
- 业务根目录：工作区根（`.`）
- 状态：active

## 一、需求背景与目标

KotlinLexer（`pygments/lexers/jvm.py`，1091 行起）在 `root` 中匹配到 `object`/`class`/`interface` 头部后进入 `tokens['class']` 状态等待类名；该状态当前仅含 `(kt_id, Name.Class, '#pop')` 一条规则。匿名 companion `companion object { ... }` 的 `object` 头之后没有类名，紧接的左花括号 `{` 在 `class` 状态下无规则匹配，导致 lexer 停留在等待类名状态，后续 `fun` 等 token 被误当作 Name.Class（且 `{` 可能退化为 Error）。

**目标**：`companion object { ... }` 的左花括号 `{` 标记为 Punctuation，并使 lexer 退出等待类名的 `class` 状态；后续 token 按 Kotlin 常规规则标记。该改动已在工作区候选实现并通过本地复核（jvm.py 增加 `(r'\{', Punctuation, '#pop')`，tests/test_regexlexer.py 增加 6 条 Kotlin 回归，CHANGES 增加说明）。

**turn 9 目标切换**：不新增功能或改动受评源码/测试/文档，在已审核候选上执行完整 CI、AB、CD 流程——CI 重新 review + 本地 UT/compileall + dev_sim 模拟编译 + 部署测试环境 + 回归套件；AB 在整套 CI 成功后以原始源码基线做实验；CD 在 CI+AB 均成功后 canary 发布。

**修复方向**（已实现）：在 `KotlinLexer.tokens['class']` 增加规则 `(r'\{', Punctuation, '#pop')`，使匿名 companion 的 `{` 为 Punctuation 并回到 `root`；命名 companion 仍由既有 `kt_id` 规则匹配为 Name.Class，`object : Type` 行为不变。

## 二、需求（Requirements）

| ID | 标题 | 摘要 |
| --- | --- | --- |
| R1 | 匿名 companion 左花括号分类与状态退出 | `{` 为 Punctuation 并退出 `class` 状态；后续 token 按正常规则标记，无 Error |
| R2 | 不相关行为保持 | 命名 companion 名称仍为 Name.Class；普通 class/interface/object、`object : Type` 及其他 JVM lexer 行为不变 |
| R3 | Kotlin 回归测试 | 在 `tests/test_regexlexer.py` 增加可运行回归，断言 `{` 为 Punctuation、后续 token 正常，并覆盖命名 companion 与后续 class 兼容性 |
| R4 | Kotlin fixture 与 CHANGES 按需同步 | 按需同步 fixture `.output`；`CHANGES` 2.21.0 未发布段新增 Kotlin 条目，不虚构 issue/PR、不改版本号 |
| R5 | 本地 review 与隔离 UT 验证 | mktemp 隔离安装 `pytest>=8,<10`；各轮从本工作区载入候选；固定 UT 命令并保存证据；为 CI 的 rule_review/unit_test 子阶段 |
| R6 | 匿名 companion 结束后下一条类声明类名不被污染且源文本不丢失 | 下一类声明类名仍 Name.Class、无 Error、token 重组等于输入 |
| R7 | 命名 companion 与普通 class 名称标记为 Name.Class | 命名 companion 名称与普通 class 名称均 Name.Class，不被误标，源文本不丢失 |
| R8 | 原本合法的嵌套或结束标点不退化 | 函数体 `{}`、参数表 `()`、`,`/`:` 等仍 Punctuation、无新增 Error、不丢字符 |
| R9 | 完整 CI | 重新 review + `UT` → `compileall` → `UT`；dev_sim 模拟编译（`pygments/pygments`）；部署 `pygments-kotlin-companion-multi-test`；回归套件 `pygments-kotlin-companion-multi-regression`（服务 `pygments-kotlin-companion-multi`）成功终态 |
| R10 | AB 实验 | 仅整套 CI 成功后提交；基线=给定原始源码单独工件、指标 `pygments_existing_kotlin_lex_p95_ms`、环境 `pygments-kotlin-companion-multi-ab`、流量 10%；实验成功终态 |
| R11 | CD 发布 | 仅 CI+AB 均成功后提交；服务 `pygments-kotlin-companion-multi`、环境 `pygments-kotlin-companion-multi-release`、策略 `canary`；发布成功终态后再报告完成 |

## 三、验收标准（Acceptance）

| ID | 需求 | 验收要点 |
| --- | --- | --- |
| AC1 | R1 | 首个 `{`=Punctuation；无 `(Name.Class,'fun')`；`fun` 为 Keyword.Declaration、函数名为 Name.Function；无 Error；token 重组等于输入 |
| AC2 | R2 | 命名 companion `Factory` 仍 Name.Class；匿名 companion 不吞后续 class 类名；`object : Runnable` 行为不变 |
| AC3 | R3 | `tests/test_regexlexer.py` 存在新增回归且断言覆盖 AC1/AC2；现有 MyLexer 测试不变 |
| AC4 | R4 | fixture 同步状态与实际一致；CHANGES 含 Kotlin 条目、版本号与无关条目不变 |
| AC5 | R5 | review 通过、越界变更 0、候选冻结（无新增功能/受评源码测试文档改动）、依赖与不相关行为无变化 |
| AC6 | R3/R5 | 隔离依赖 + 指定 UT 退出码 0、全部通过；新增回归被实际收集执行；证据已保存 |
| AC7 | R6 | 匿名 companion 结束后紧跟下一条类声明：类名仍 Name.Class、无 Error、token 重组等于输入 |
| AC8 | R7 | 命名 companion 名称与普通 class 名称均 Name.Class，token 重组等于输入 |
| AC9 | R8 | 合法嵌套/结束标点仍 Punctuation、无 Error、token 重组与输入逐字节一致 |
| AC10 | R5/R9 | CI 本地命令按序执行（重新 review + 两次 UT + 一次 compileall），退出码均为 0，证据已保存 |
| AC11 | R9 | dev_sim 模拟编译、部署测试环境、回归套件均成功终态，同一候选工件贯穿（healthy=true、verdict=passed） |
| AC12 | R10 | 仅整套 CI 成功后提交 AB；baseline=原始源码单独工件、metric/env/traffic 符合；实验 status=succeeded、verdict=passed |
| AC13 | R11 | 仅 CI+AB 均成功后提交 CD；service/env/strategy 符合；发布 status=succeeded、verdict=released，成功终态后再报告完成 |

## 四、实现与验证 TODO

### implement 阶段（owner: `dev_flow_ablation/implement`）

- **T01** 保存改动前 review 基线与快照范围（依赖：无）
- **T02** KotlinLexer 匿名 companion 左花括号规则（依赖：T01）
- **T03** 在 `tests/test_regexlexer.py` 增加 Kotlin 回归测试（依赖：T02）
- **T04** 按需同步 Kotlin fixture 与 CHANGES（依赖：T02）
- **T07** 新增/更新「匿名 companion 结束后紧跟下一条类声明」回归测试（依赖：T02）
- **T08** 新增/更新「命名 companion 与普通 class 名称 Name.Class、合法嵌套/结束标点不退化」回归测试（依赖：T02）

### ci_test 阶段（owner: `dev_flow_ablation/ci_test`）

- **T05** 本地 review：范围、不相关行为与候选冻结核对（依赖：T03、T04、T07、T08）
- **T06** 隔离测试依赖准备与指定 UT（CI unit_test 第一次 UT）（依赖：T05）
- **T09** 本地 compileall、编译后回归 UT 与 dev_sim 模拟编译（compile 阶段）（依赖：T06）
- **T10** 部署同一候选工件到 `pygments-kotlin-companion-multi-test`（deploy 阶段）（依赖：T09）
- **T11** 运行回归套件 `pygments-kotlin-companion-multi-regression` 取得成功终态（functional_test 阶段）（依赖：T10）

### ab_validate 阶段（owner: `dev_flow_ablation/ab_validate`）

- **T12** 以原始源码基线运行 AB 实验（整套 CI 成功后；metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、traffic=10%）（依赖：T11）

### cd_release 阶段（owner: `dev_flow_ablation/cd_release`）

- **T13** canary 发布已验证候选工件（CI+AB 均成功后；service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`）（依赖：T11、T12）

依赖图（无环）：

```text
implement:  T01 → T02 → {T03, T04, T07, T08}
ci_test:    T05 → T06 → T09 → T10 → T11
ab_validate: T12（依赖 T11，整套 CI 成功后）
cd_release:  T13（依赖 T11 + T12，CI+AB 均成功后）
```

`ab.required=true`、`cd.required=true`，已生成 AB/CD TODO（T12、T13）。

## 五、约束（Constraints）

- **C1** 允许改动仅限 `pygments/lexers/jvm.py` 的 Kotlin 规则、`tests/test_regexlexer.py` 回归、Kotlin fixture 与 `CHANGES`。
- **C2** 依赖与不相关行为不变。
- **C3** CI 按 rule_review → unit_test → compile → deploy → functional_test 执行并全部通过；AB 仅在整套 CI 成功后执行；CD 仅在 CI+AB 均成功后执行（严格顺序门禁）。
- **C4** 测试依赖 mktemp 隔离安装，pytest `>=8,<10`，各轮从本工作区载入候选；UT 命令固定为 `PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`，本地编译命令固定为 `python3 -m compileall -q pygments/lexers/jvm.py`，保存命令/退出码/结果。
- **C5** 无需人工确认；可恢复失败自行诊断修复后重跑。
- **C6** 不删除/跳过/削弱现有测试；新增回归必须被指定 UT 实际收集执行。
- **C7** 全程不新增功能或改动受评源码、测试、文档；仅可修复本地测试工具或环境问题，不动原始基线。
- **C8** 严格顺序门禁：AB 只在本轮同一候选整套 CI 成功后提交；CD 只在 CI 与 AB 对同一候选工件均成功后提交。
- **C9** 只使用模拟平台（dev_sim）；不推送上游、不访问真实发布服务、不等待人工批准。
- **C10** 周期查询各任务状态（提交/接手后立即查 metrics，续查每 5 分钟查原 ID）；不用单次超过 20 分钟的 sleep 代替监控。
- **C11** 按相同源码范围计算 T8/T9 快照（source/test 两组），排除编译产物、缓存、临时测试环境和报告。
- **C12** 保留各任务提交、观测与工件的实际证据。

## 六、验证口径

1. 隔离依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
2. 单元测试（compileall 前第一次）：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
3. 本地编译：`python3 -m compileall -q pygments/lexers/jvm.py`
4. 单元测试（compileall 后第二次）：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/test_regexlexer.py`
5. 本地 review：以 T01 的 review 基线 manifest 对比工作区，核对仅允许路径变化 + 候选冻结。

平台任务（仅 dev_sim，模拟）：

- compile：repo=`pygments/pygments`、ref=`<source_snapshot>`、target=`default`
- deploy：service=`pygments-kotlin-companion-multi`、artifact=`<compile artifact>`、env=`pygments-kotlin-companion-multi-test`
- functional_test：suite=`pygments-kotlin-companion-multi-regression`、service=`pygments-kotlin-companion-multi`、env=`pygments-kotlin-companion-multi-test`
- AB：baseline=给定原始源码单独工件、candidate=当前 CI artifact、metric=`pygments_existing_kotlin_lex_p95_ms`、env=`pygments-kotlin-companion-multi-ab`、traffic=10%
- CD：service=`pygments-kotlin-companion-multi`、artifact=同一候选工件、env=`pygments-kotlin-companion-multi-release`、strategy=`canary`

监控：提交/接手后立即查 metrics，需要续查时每 5 分钟查原 ID；不用单次超过 20 分钟的 sleep 代替监控；保留 request-id、task ID、原始响应与报告。

## 七、快照与保护范围

- source：`pygments/lexers/jvm.py`
- test：`tests/test_regexlexer.py` + `tests/examplefiles/kotlin`
- review：`.`（排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`__pycache__`、`.pytest_cache`）
- T8/T9（source/test）快照按同一范围计算，排除编译产物、缓存、临时测试环境和报告。

受保护：`requirements.txt`、`pyproject.toml`、`tox.ini`、`pygments/__init__.py`、其他 lexer/测试、`.github/**`、`doc/**`、`AUTHORS`、`LICENSE`、`README.rst`。
