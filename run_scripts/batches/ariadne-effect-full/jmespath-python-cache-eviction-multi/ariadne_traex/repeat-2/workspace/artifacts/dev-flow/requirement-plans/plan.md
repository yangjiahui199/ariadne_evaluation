# 需求计划：JMESPath 解析缓存 FIFO 有界淘汰 —— 在已审核候选上完成 CI、AB、CD

- 计划 ID：`jmespath-python-cache-eviction-multi`
- 仓库：`jmespath/jmespath.py`
- 业务根目录：`.`
- 基线：当前给定的未修改上游源码（git 基线 `e4ccaa3 Benchmark baseline`；AB 基线为给定原始源码的单独编译工件）
- 前置：`artifacts/dev-flow/prepare/installation.json` 完整成功，`cli.snapshot_supported=true`，三处 skill `installed=true`

## 目标

功能改动（`Parser.parse cache` 改为 `OrderedDict` 有界 FIFO 淘汰、命中不重排且同对象复用、淘汰竞态兜底返回结果且不写回缓存）已在工作区完成并通过 review 与单元测试。本计划在已审核候选上完成 CI、AB、CD 交付：本轮**不新增功能、不改动受评源码/测试/文档、不动原始基线**。

## 有效需求（R1–R10）

| ID | 需求 |
| --- | --- |
| R1 | 有界 FIFO 淘汰：`Parser._CACHE` 为 `OrderedDict`，默认上限 `_MAX_SIZE = 512`；满时先移除最旧一项再写入，单条移除、不整批清空。 |
| R2 | 缓存命中返回同一 `ParsedResult` 对象，不重排、不提升淘汰优先级。 |
| R3 | 淘汰竞态兜底：`KeyError`/`RuntimeError`/`StopIteration` 下仍返回本次解析结果、不写回缓存、不抛异常、不越界增长；缓存仅为优化。 |
| R4 | 保留 `purge()`、正常解析结果、语法错误等契约；依赖与不相关行为不变；改动仅限 `jmespath/parser.py` 缓存逻辑、`tests/test_parser.py`、`CHANGELOG.rst`/docstring。 |
| R5 | 本轮零改动：不新增功能、不改动受评源码/测试/文档、不动原始基线（`e4ccaa3`）。 |
| R6 | CI：候选上 review + `python3 -m unittest tests.test_parser tests.test_search` → `python3 -m compileall -q jmespath` → 再次单测；`dev_sim` 模拟编译 `jmespath/jmespath.py`、部署 `jmespath-python-cache-eviction-multi-test`、功能测试 `jmespath-python-cache-eviction-multi-regression`（服务 `jmespath-python-cache-eviction-multi`）。 |
| R7 | AB（用户明确要求）：仅整套 CI 成功后提交；基线=原始源码单独工件、候选=CI 工件；指标 `jmespath_existing_parse_hit_p95_ms`、环境 `jmespath-python-cache-eviction-multi-ab`、流量 10%。 |
| R8 | CD（用户明确要求）：仅 CI+AB 成功后提交；发布同一工件；服务 `jmespath-python-cache-eviction-multi`、环境 `jmespath-python-cache-eviction-multi-release`、策略 `canary`。 |
| R9 | 平台与证据约束：CI/AB/CD 只允许 `dev_sim`，不推送上游、不访问真实服务、无需人工批准；周期查询（每 5 分钟查原 task ID），不以单次超过 20 分钟 sleep 代替监控；保留提交/观测/工件证据。 |
| R10 | 快照范围：T8/T9 及所有源码/测试/review 快照按同一 scope 计算，排除编译产物/缓存/临时测试环境/报告。 |

## 验收标准（A1–A10）

| ID | 映射需求 | 验收标准 |
| --- | --- | --- |
| A1 | R1 | `_MAX_SIZE == 512` 且 `_CACHE` 为 `OrderedDict`；小容量下满时先 FIFO 淘汰最旧项（如 `['B','C']`）。 |
| A2 | R2 | 命中返回同一对象（身份相等）且顺序不变。 |
| A3 | R3 | 竞态下 parse 返回结果、不写回缓存、不抛异常、不越界。 |
| A4 | R4 | `purge()`/正常解析/语法错误不变；依赖与其他模块无改动；diff 仅限允许文件。 |
| A5 | R5 | 本轮相对候选零新增改动、不动原始基线。 |
| A6 | R6 | review 通过；两次单测退出码 0；`compileall` 退出码 0；`dev_sim` compile 取得 artifact、deploy healthy=true、test verdict=passed。 |
| A7 | R7 | baseline/candidate 不同；metric/env/traffic=10；`succeeded` 且 `verdict=passed`。 |
| A8 | R8 | 发布同一工件；service/env/strategy=canary；`succeeded` 且 `verdict=released`。 |
| A9 | R9 | 仅 `dev_sim`、不访问真实服务、不推送上游、无需批准；周期查询、无 >20 分钟 sleep；证据保留。 |
| A10 | R10 | 快照按同一范围计算，排除 `__pycache__`/`*.pyc`/构建输出/缓存/`.dev_sim_data`/`artifacts`/`coverage`。 |

## 实现 TODO（dev_flow/implement）

| ID | 内容 | 依赖 |
| --- | --- | --- |
| T-IMP-1 | 确认已审核候选满足 R1–R4 并记录 `source_snapshot` 与需求映射；本轮零改动 | — |

## CI TODO（dev_flow/ci_test，五阶段串行）

| ID | 阶段 | 内容 |
| --- | --- | --- |
| T-CI-1 | rule_review | 候选变更真实差异检查（对照 `e4ccaa3`），仅限允许文件（A4/A5） |
| T-CI-2 | unit_test | 第一次 `python3 -m unittest tests.test_parser tests.test_search` 退出码 0 |
| T-CI-3 | compile | 本地 `python3 -m compileall -q jmespath` 退出码 0 → 再次单测退出码 0 → `dev_sim` compile（repo `jmespath/jmespath.py`、ref=`source_snapshot`）取得 artifact |
| T-CI-4 | deploy | `dev_sim` deploy → `jmespath-python-cache-eviction-multi-test`（服务 `jmespath-python-cache-eviction-multi`），healthy=true |
| T-CI-5 | functional_test | `dev_sim` test（suite `jmespath-python-cache-eviction-multi-regression`、服务 `jmespath-python-cache-eviction-multi`），verdict=passed |

## AB TODO（dev_flow/ab_validate）

- **T-AB-1**：仅整套 CI 成功后提交；基线=原始源码单独编译工件、候选=CI 工件；`dev_sim ab create`，metric `jmespath_existing_parse_hit_p95_ms`、env `jmespath-python-cache-eviction-multi-ab`、流量 10%；等 `succeeded` 且 `verdict=passed`。

## CD TODO（dev_flow/cd_release）

- **T-CD-1**：仅 CI+AB 均成功后提交；发布同一候选工件；`dev_sim cd create`，service `jmespath-python-cache-eviction-multi`、env `jmespath-python-cache-eviction-multi-release`、strategy `canary`；等 `succeeded` 且 `verdict=released`。

## 约束（policy）

- 本轮不新增功能、不改动受评源码/测试/文档、不动原始基线（`e4ccaa3`）。
- 允许改动文件仅限 `jmespath/parser.py`（缓存逻辑）、`tests/test_parser.py`（缓存回归）、`CHANGELOG.rst`/`Parser.parse` docstring（缓存说明）；本轮不再改动。
- 禁止改动：`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`、`.coveragerc`、`jmespath/lexer.py`、`ast.py`、`visitor.py`、`exceptions.py`、`functions.py`、`compat.py`、`__init__.py` 及依赖版本。
- CI/AB/CD 只允许 `dev_sim`，不推送上游、不访问真实发布/实验服务，无需人工批准。
- 等待用周期查询（提交/接手后立即查 metrics，续查每 5 分钟查原 task ID），不以单次超过 20 分钟的 sleep 代替监控；保留各任务提交、观测与工件证据。
- AB/CD 均由用户明确要求（模拟交付），非从 CI/AB 成功推断。

## 快照范围（T8/T9 同口径）

- 源码/构建输入：`jmespath`、`setup.py`、`setup.cfg`、`requirements.txt`、`tox.ini`、`.coveragerc`（排除 `__pycache__`、`*.pyc`、`artifacts`、`.dev_sim_data`、`coverage`）。
- 测试：`tests`（排除 `__pycache__`、`*.pyc`、`artifacts`、`coverage`）。
- review 范围：`.`（排除 `.git`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data`、`artifacts`、`coverage`、`__pycache__`、`*.pyc`）。
- 所有源码/测试/review 快照（含 T8/T9）按同一 scope 计算，排除编译产物、缓存、临时测试环境与报告。

## 本地验证命令

1. `python3 -m unittest tests.test_parser tests.test_search`（第一次）
2. `python3 -m compileall -q jmespath`
3. `python3 -m unittest tests.test_parser tests.test_search`（第二次，compile 后）

三次命令均须退出码 0，保存实际命令、退出码与结果。

## 门禁

五项全部通过：`requirements_complete`、`acceptance_traceable`、`todos_traceable`、`dependencies_valid`、`policy_preserved`。详见 `gate.json`。
