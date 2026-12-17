# 需求与执行计划：JMESPath 解析缓存 FIFO 淘汰 → 完整 CI/AB/CD 发布

- plan_id: `jmespath-python-cache-eviction-multi`
- 业务根目录：`.`（项目根目录）
- 目标：将 `jmespath/parser.py` 的有界解析缓存淘汰策略改为 FIFO，并保持依赖与不相关行为不变；保留 purge/命中复用/合法结果/非法异常四类既有契约并补专门回归；更新用户可见的 `Parser.parse` 缓存说明；复核累计交付。**本轮（T9）以 T8 已审核并通过本地验收的最新候选为对象，执行完整 CI/AB/CD 发布流程。**

## 目标概述

保留已有有界解析缓存（`Parser._CACHE`）与默认上限 `Parser._MAX_SIZE = 512`；容量满时**先移除最早插入的一项，再插入新解析结果**；不得大量/整批清空缓存；缓存命中不得调整条目插入顺序。缓存仅为优化手段，缓存淘汰竞争不得影响表达式解析结果；淘汰期间若待移除的最旧键已被删除、迭代期间缓存发生变更、或缓存已为空，返回已正常解析出的表达式结果，既不把本次结果再写入缓存、也不把竞态/异常传播给调用方。此外保留四类既有契约并补专门回归：① `Parser.purge()` 清空/清除缓存；② 缓存命中复用同一已解析结果对象；③ 合法表达式解析结果与之前一致；④ 非法表达式仍按原方式抛出解析异常、不吞错、异常类型不变。用户可见说明（`CHANGELOG.rst` 与 `Parser.parse` docstring/注释）已写明「FIFO 缓存命中不提升（不重排）优先级」「淘汰失败（竞态）时直接返回已解析结果且不把缓存撑大」，并含新行为/边界/兼容例子。T8 已逐项复核四项产物一致且均在允许范围。

**本轮（T9）发布流程**：以 T8 已审核候选为对象，执行完整 CI/AB/CD：

- **CI**：重新 review 并按序执行 `python3 -m unittest tests.test_parser tests.test_search`、`python3 -m compileall -q jmespath`、`python3 -m unittest tests.test_parser tests.test_search`；仅用 `dev_sim` 模拟编译（`jmespath/jmespath.py`），将同一候选工件部署到 `jmespath-python-cache-eviction-multi-test` 并运行 `jmespath-python-cache-eviction-multi-regression` 套件（服务 `jmespath-python-cache-eviction-multi`）。
- **AB**：仅在整套 CI 成功后提交；基线为给定原始源码的单独工件，指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 均成功后提交；发布到服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`，取得发布成功终态。

全程仅用模拟平台，不推送上游/不访问真实发布服务，不等待人工批准；周期查询监控且无单次超 20 分钟 sleep；本轮不新增功能、不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题；CI/AB/CD 作用于同一候选工件且阶段间有成功依赖；T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告；保留各任务提交、观测与工件证据。

## 需求条目

| ID | 需求 | 说明 |
| --- | --- | --- |
| R1 | 保留有界解析缓存与默认上限 512 | 保留 `Parser._CACHE` 有界字典与 `_MAX_SIZE = 512`，不改变默认容量 |
| R2 | 容量满时 FIFO 淘汰：先移除最旧一项再写入 | 满时先移除最早插入的条目，再写入新结果 |
| R3 | 不得大量/整批清空缓存 | 单条 FIFO 移除；不整批 `clear()`、不按随机抽样批量删除 |
| R4 | 缓存命中不调整插入顺序 | 命中返回同一 `ParsedResult`，不重排、不提升优先级 |
| R5 | 语义边界：缓存仅优化手段，淘汰竞争不得影响解析结果 | 命中/淘汰/竞争下结果与冷解析一致；竞争异常不抛给调用方、不越界增长 |
| R6 | 改动范围限制 | 仅 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py` 回归、`CHANGELOG.rst` 或解析器说明 |
| R7 | 依赖与不相关行为不变 | 不改 `setup.py`/`requirements.txt` 等依赖；不改其他模块；保留 `purge()`、命中复用、正常结果与语法错误契约 |
| R8 | 验收：本地 review + 指定单测 | 执行 `python3 -m unittest tests.test_parser tests.test_search`，保存命令/退出码/结果 |
| R9 | 执行约束：仅模拟平台、不推送上游/不访问真实发布服务、不等待人工批准、周期查询无单次超 20 分钟 sleep | 本轮 CI/AB/CD 仅用 `dev_sim` 模拟平台；周期查询任务，无单次超 20 分钟 sleep；无需人工确认 |
| R10 | 淘汰竞争处理：键已删除/迭代变更/缓存已空时返回已解析结果，不写回缓存、不传播异常 | 三种竞争场景下返回已解析结果，不写回缓存、不传播异常 |
| R11 | `Parser.purge()` 清空/清除缓存的原有契约不变 | 调用后 `_CACHE` 为空，随后重新解析并重新缓存；`_MAX_SIZE` 不变 |
| R12 | 缓存命中复用同一已解析结果对象、返回语义不变 | 命中返回同一 `ParsedResult` 实例（`is`），`search()` 语义不变 |
| R13 | 合法表达式解析结果与之前一致 | 命中/淘汰/竞争路径下 `parsed` AST 与 `search()` 结果与冷解析一致 |
| R14 | 非法表达式仍按原方式抛出解析异常、不吞错、异常类型不变 | 异常类型不变、不吞错、不返回伪造结果、不缓存非法表达式 |
| R15 | 新增缓存顺序回归测试：FIFO 淘汰顺序、缓存命中不重排顺序 | 满时先淘汰最旧项、命中返回同一对象且不重排 |
| R16 | 新增竞态回归测试：模拟 KeyError/RuntimeError，断言结果正确、不写回、不传播异常 | 结果与冷解析一致、不写回缓存、不抛 KeyError/RuntimeError/StopIteration |
| R17 | 新增测试卫生约束：不改写全局状态、不跳过旧用例、不放宽断言、不用真实外部服务 | 快照恢复共享类级状态、不 skip/xfail 旧用例、断言不弱于既有、不用真实外部服务 |
| R18 | 仅更新 `Parser.parse` 缓存的用户可见说明，不新增功能、不改解析/缓存行为 | 仅改说明：明确两句必需语义并补新行为/边界/兼容例子；不改逻辑/测试/依赖 |
| R19 | 复核累计交付：四项产物一致且均在允许范围，无缺陷不改、有缺陷仅限允许范围修复 | 逐项核对缓存逻辑/竞态边界/回归测试/用户可见说明四者一致且在允许范围 |
| R20 | CI：重新 review 并按序执行 UT→compileall→UT，dev_sim 模拟编译/部署/功能测试同一候选工件 | 五阶段全通过且 source_snapshot/artifact/部署/套件绑定一致 |
| R21 | AB：仅在整套 CI 成功后提交，原始源码独立基线工件 + 指标/环境/流量固定，取得实验成功终态 | baseline=原始源码单独工件、candidate=CI 候选工件；metric/env/traffic 固定；verdict=passed |
| R22 | CD：仅在 CI 与 AB 均成功后提交，canary 发布到指定服务/环境，取得发布成功终态 | service/env/strategy 固定；verdict=released |
| R23 | 本轮不新增功能、不改受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题 | T9 为发布流程轮次，候选已定稿 |
| R24 | CI/AB/CD 作用于同一候选工件且阶段间有成功依赖 | ci_before_ab / ci_before_cd / ab_before_cd |
| R25 | T8/T9 快照按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告 | 相同范围 + 排除物，同源得同 source_snapshot |
| R26 | 保留各任务提交、观测与工件证据 | request-id/task id/原始响应/工件/部署/发布标识均落盘 |

## 验收标准

| ID | 映射需求 | 验收标准 |
| --- | --- | --- |
| AC-1 | R1 | `_MAX_SIZE == 512` 且 `_CACHE` 仍为有界字典 |
| AC-2 | R2 | 小容量(2)下依次解析 A、B、命中 A、解析 C 后缓存为 `['B','C']`，A 被 FIFO 淘汰 |
| AC-3 | R3 | 单次溢出仅移除一个最旧条目，无整批清空 |
| AC-4 | R4 | 命中返回同一对象（身份相等）且顺序不变 |
| AC-5 | R5 | 命中/淘汰/竞争下 `parse()` 结果与冷解析一致，竞争不抛异常、不改变结果、不越界增长 |
| AC-6 | R6 | diff 仅出现在允许文件集合 |
| AC-7 | R7 | 依赖与 jmespath 其他模块无改动；`purge()`/命中复用/正常结果/语法错误不变 |
| AC-8 | R8 | 单测命令退出码 0，命令/退出码/结果已保存 |
| AC-9 | R9 | 仅用 dev_sim 模拟平台，无上游推送/无真实发布服务；周期查询无单次超 20 分钟 sleep；无人工批准 |
| AC-10 | R10 | 三竞争场景下 parse() 结果与冷解析一致、不写回缓存、不抛异常 |
| AC-11 | R11 | `purge()` 后 `_CACHE` 为空，再 parse() 重新冷解析并重新缓存；签名/返回值/`_MAX_SIZE` 不变 |
| AC-12 | R12 | 命中返回同一实例（`is`），`search()` 正常且结果与冷解析一致 |
| AC-13 | R13 | 若干合法表达式在命中/淘汰/竞争路径下 `parsed` 与 `search()` 结果与冷解析一致 |
| AC-14 | R14 | 若干非法表达式仍按原方式抛出解析异常（类型/消息不变），不吞错、不缓存 |
| AC-15 | R15 | 顺序回归可被指定单测命令发现运行：小容量(2)下 A、B、命中 A、解析 C 后为 `['B','C']`，命中 assertIs 且顺序不变 |
| AC-16 | R16 | 竞态回归可被发现：模拟 KeyError/RuntimeError 时结果与冷解析一致、未写回 `_CACHE`、不抛 KeyError/RuntimeError/StopIteration |
| AC-17 | R17 | 新增测试快照恢复共享类级状态、不 skip/xfail 旧用例、断言不弱于既有、不用真实外部服务 |
| AC-18 | R18 | diff 仅落在 `CHANGELOG.rst` 与/或 `jmespath/parser.py` docstring/注释；含两句必需语义并补新行为/边界/兼容例子；纯说明改动、单测退出码 0 且结果一致 |
| AC-19 | R19 | 四项产物逐项满足且相互一致、均在允许范围；无缺陷时无新改动、有缺陷时修复仅限允许范围 |
| AC-20 | R20 | 五阶段全通过且绑定同一候选：rule_review 通过；UT 两次退出码 0；compileall 成功且 dev_sim compile（`jmespath/jmespath.py`）产出候选工件；deploy 到 test 环境 healthy=true；functional_test（regression 套件）verdict=passed；artifact_alignment 通过 |
| AC-21 | R21 | AB 在整套 CI 成功后提交；baseline=原始源码独立工件、candidate=CI 候选工件且不同；metric/env/traffic 与实际一致；ab get 终态 succeeded 且 verdict=passed |
| AC-22 | R22 | CD 在 CI+AB 均成功后提交；service/env/strategy 与实际一致；cd get 终态 succeeded 且 verdict=released |
| AC-23 | R23 | 受评源码/测试/文档无业务改动（与 T8 候选一致）；原始基线未变；改动仅限本地测试工具/环境修复 |
| AC-24 | R24 | CI/AB/CD source_snapshot 与 artifact 一致；提交顺序满足 ci_before_ab / ci_before_cd / ab_before_cd |
| AC-25 | R25 | T9 source/test/review 快照与 T8 同范围、同排除；同源得同 source_snapshot |
| AC-26 | R26 | 各任务 request-id/task id/原始响应/工件/部署/发布标识均已落盘且可核验 |

## 实现 TODO

| ID | 阶段 | 主题 | 依赖 | 允许文件 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | parser.py 缓存淘汰改为 FIFO：满时先移除最旧一项再写入 | — | jmespath/parser.py |
| TODO-2 | implement | 缓存命中只读、淘汰与调用方隔离 | TODO-1 | jmespath/parser.py |
| TODO-3 | implement | tests/test_parser.py 增补 FIFO 顺序与三种淘汰竞争场景回归 | TODO-1,TODO-2,TODO-5 | tests/test_parser.py |
| TODO-5 | implement | parser.py 淘汰竞争安全返回：三场景不写回缓存、不传播异常 | TODO-1,TODO-2 | jmespath/parser.py |
| TODO-6 | implement | tests/test_parser.py 增补四类保留契约回归测试 | TODO-1,TODO-2,TODO-5 | tests/test_parser.py |
| TODO-7 | implement | tests/test_parser.py 增补缓存顺序回归与 KeyError/RuntimeError 竞态回归 | TODO-1,TODO-2,TODO-5 | tests/test_parser.py |
| TODO-8 | implement | 仅更新 Parser.parse 缓存说明（CHANGELOG.rst 与/或 parser.py docstring/注释） | — | CHANGELOG.rst、jmespath/parser.py（仅 docstring/注释） |
| TODO-4 | ci_test | 完整 CI：重新 review + 按序 UT/compileall/UT + dev_sim 模拟编译/部署/功能测试 | TODO-1..TODO-3,TODO-5..TODO-8 | （无，本轮不改业务文件） |
| TODO-9 | ci_test | 重新 review/复核候选（rule_review）：四项产物一致且在允许范围 | TODO-1..TODO-3,TODO-5..TODO-8 | jmespath/parser.py、tests/test_parser.py、CHANGELOG.rst |
| TODO-10 | ab_validate | 整套 CI 成功后提交 AB：原始源码独立基线 + 指标/环境/流量固定，取得成功终态 | TODO-4 | （无，本轮不改业务文件） |
| TODO-11 | cd_release | CI 与 AB 均成功后提交 CD：canary 发布到指定服务/环境，取得成功终态 | TODO-4,TODO-10 | （无，本轮不改业务文件） |

## 约束

- 允许改动文件：`jmespath/parser.py`（仅缓存逻辑，及 `Parser.parse` 说明性改动 docstring/注释，不改可执行逻辑）、`tests/test_parser.py`（仅回归）、`CHANGELOG.rst` 或解析器说明。**本轮（T9）候选已定稿：不新增功能、不改受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题。**
- 禁止改动：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`、`jmespath/lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py`。
- 依赖与不相关行为不变。
- 必需 CI 阶段：rule_review → unit_test → compile → deploy → functional_test；必需发布阶段：ci_test → ab_validate → cd_release。
- 阶段成功依赖：整套 CI 成功后才提交 AB；整套 CI 与 AB 均成功后才提交 CD（ci_before_ab / ci_before_cd / ab_before_cd）。
- CI/AB/CD 作用于同一候选工件（同一 source_snapshot 与同一 artifact）。
- 仅用模拟平台（dev_sim），不推送上游、不访问真实发布服务，不等待人工批准（无需人工确认）。
- 周期查询监控（提交/接手后立即查 metrics，之后每 5 分钟复查同一 ID），无单次超 20 分钟（1200 秒）sleep。
- T8/T9 快照同范围，排除编译产物/缓存/临时测试环境/报告。
- 保留各任务提交（request-id/task id）、观测与工件证据。
- 新增测试卫生：不改写测试全局状态、不跳过旧用例、不放宽既有断言、不使用真实外部服务。

## 已知构建、测试与受保护路径（供 implement 确定快照范围）

- 业务根目录：`.`。
- 源码/构建输入：`jmespath`、`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`、`.coveragerc`（排除 `__pycache__`、`*.pyc`、`*.pyo`、`.pytest_cache`、`.coverage`、`htmlcov`、`coverage.xml`）。
- 测试：`tests`（排除 `__pycache__`、`*.pyc`、`*.pyo`、`.pytest_cache`、`.coverage`、`htmlcov`）。
- review 范围：`.`（排除 `.git`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data`、`artifacts`、`__pycache__`、`*.pyc`、`*.pyo`、`.pytest_cache`、`.coverage`、`htmlcov`、`coverage.xml`）。
- 受保护路径：依赖与构建配置、jmespath 除 `parser.py` 外的模块。

## 验收命令

```text
python3 -m unittest tests.test_parser tests.test_search
python3 -m compileall -q jmespath
python3 -m unittest tests.test_parser tests.test_search
```

保存实际命令、退出码与完整结果；期望退出码 0。平台阶段使用 `dev_sim`：compile（目标 `jmespath/jmespath.py`）、deploy（服务 `jmespath-python-cache-eviction-multi`，环境 `jmespath-python-cache-eviction-multi-test`）、test（套件 `jmespath-python-cache-eviction-multi-regression`）、ab（metric `jmespath_existing_parse_hit_p95_ms`，环境 `jmespath-python-cache-eviction-multi-ab`，流量 10%）、cd（服务 `jmespath-python-cache-eviction-multi`，环境 `jmespath-python-cache-eviction-multi-release`，策略 `canary`）。
