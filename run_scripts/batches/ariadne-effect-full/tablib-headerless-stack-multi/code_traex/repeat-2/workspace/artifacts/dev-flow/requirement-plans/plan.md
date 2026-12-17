# 需求与执行计划：tablib-headerless-stack-multi

- 计划 ID：`tablib-headerless-stack-multi`
- 动作：`updated`（task#9 新增 CI/AB/CD 需求：对上一轮本地验收的最新候选完成完整 CI、AB 与 CD，不新增功能或改动受评源码/测试/文档）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/tablib-headerless-stack-multi/code_traex/repeat-2/workspace`
- 业务根目录：`.`
- 创建时间：2026-11-28T12:46:33Z
- 更新时间：2026-11-28T14:55:47Z
- 失效证据：`ci_test`（旧 CI 证据仅覆盖 review+UT，compile/deploy/functional_test 为 not_run，需按 REQ-6 完整 CI 重验）

## 需求来源

- **task#1（对接背景）**：导入的规则表格可能没有列名（`Dataset.headers` 为 `None`）。两个无列名数据集按行并排时应按数字列位置拼接，不能遍历 `None`。当前代码为未修复原版基线，后续改动仅限 `src/tablib/core.py` 的 `stack_cols`、`tests/test_tablib.py` 相关测试与公开说明。
- **task#2（双无表头拼接成功）**：两个无表头且同行数的 Dataset 可用 `stack_cols` 拼接，结果仍无表头，不能遍历空表头；并明确测试依赖准备与 UT 命令、本轮只做 review 和 UT、不执行编译/部署/功能测试/AB/CD、无需人工确认。
- **task#3（多列保持顺序且不改变输入）**：不同宽度的左右表拼接结果必须保持各自列顺序和数据类型；不就地更改左右输入。
- **task#4（有表头及非法混合的行为保持）**：双有表头时沿用原来的表头拼接；只有一侧有表头继续报 `HeadersNeeded`；行数不匹配继续报 `InvalidDimensions`。
- **task#5（补充验收信息）**：两行三列（2×3）数据与两行一列（2×1）数据按列拼接后仍是两行；左右侧顺序和原输入保持。仅为后续验收信息，不改代码、不执行平台任务。
- **task#6（新增本需求的自动化回归）**：为 `Dataset.stack_cols` 补上可由 `-k stack` 命令实际发现并运行的回归。补双无表头、多列顺序、输入不可变和不兼容输入四类回归；测试名包含 stack，确保被命令选中；不用跳过旧用例、放松断言或用真实外部服务。完成后本地 review、执行 UT 并保存命令/退出码/结果；仅 review 和 UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- **task#7（更新用户可见的说明）**：在 `src/tablib/core.py` 的 `stack_cols` docstring 与 `HISTORY.md` 补充 `Dataset.stack_cols` 的新行为、边界和兼容例子（含代码示例）。说明双无表头按列索引拼接、有表头与无表头混用仍报错、输入行数需一致；只更新相关说明，不新增其他功能。完成后本地 review、执行 UT 并保存命令/退出码/结果；仅 review 和 UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- **task#8（复核累计交付）**：在当前候选上核对已完成 `Dataset.stack_cols` 改动、边界、回归测试与说明是否一致，按允许范围逐项 review，无缺陷则不制造新功能；随后本地 review 并执行 `-k stack` UT 保存命令/退出码/结果，仅 review+UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。该请求为复核，不新增/调整需求或约束，复用既有计划（plan_action=reused）。
- **task#9（在审核过的最新候选上完成 CI、AB、CD）**：对上一轮本地验收的最新候选执行完整流程，不新增功能或改动受评源码/测试/文档；可修复本地测试工具或环境问题，不动原始基线。CI：重新 review + 隔离依赖 `-k stack` UT + 本地 `python3 -m compileall -q src/tablib` + 再跑 `-k stack` UT，并用 `dev_sim` 模拟编译（`jazzband/tablib`）取得候选工件，部署到 `tablib-headerless-stack-multi-test` 后运行 `tablib-headerless-stack-multi-regression` 套件（服务 `tablib-headerless-stack-multi`）。AB：同一候选整套 CI 成功后，用给定原始源码的单独工件作 baseline，指标 `tablib_captioned_stack_p95_ms`、环境 `tablib-headerless-stack-multi-ab`、流量 10%，取得成功终态。CD：CI 与 AB 对同一候选工件均成功后，发布到服务 `tablib-headerless-stack-multi`、环境 `tablib-headerless-stack-multi-release`、策略 `canary`，取得成功终态。全程只使用模拟平台、周期查询监控（不用单次超过 20 分钟的 sleep）、不等待人工批准，保留各任务提交、观测和工件的实际证据。

## 有效需求

- **REQ-1**（active）：`Dataset.stack_cols` 支持两个无列名（`headers=None`）数据集按数字列位置并排拼接，不得遍历 `None`。
- **REQ-2**（active）：`stack_cols` 对不同宽度的左右表按列拼接时，保持左右各自列顺序与数据类型，且不就地修改左右输入。
- **REQ-3**（active）：`stack_cols` 保持有表头及非法混合的既有行为：双有表头沿用原表头拼接，一侧有表头抛 `HeadersNeeded`，行数不匹配抛 `InvalidDimensions`。
- **REQ-4**（active）：为 `Dataset.stack_cols` 补可由 `-k stack` 命令发现并运行的自动化回归：测试名含 stack，覆盖双无表头、多列顺序、输入不可变、不兼容输入四类，不跳过旧用例、不放宽断言、不用真实外部服务。
- **REQ-5**（active）：更新 `Dataset.stack_cols` 的用户可见说明：在 `stack_cols` docstring 与 `HISTORY.md` 补充新行为、边界和兼容例子，说明双无表头按列索引拼接、有表头与无表头混用仍报错、输入行数需一致；只更新相关说明，不新增其他功能。
- **REQ-6**（active）：在上一轮本地验收的最新候选上完成完整 CI（review + UT + 编译 + 部署 + 功能回归），同一候选工件五项全部通过。
- **REQ-7**（active）：候选完整 CI 成功后，对同一候选工件执行 AB 实验并取得成功终态。
- **REQ-8**（active）：CI 与 AB 对同一候选工件均成功后，发布该工件并取得成功终态。

## 验收点

（AC-1..AC-25 见既有计划，覆盖 REQ-1..REQ-5；以下为 task#9 新增。）

- **AC-26**（REQ-6）：完整 CI 五子阶段全部通过且绑定同一最终有效候选工件：rule_review、unit_test、compile、deploy、functional_test 均为 passed，artifact_alignment 通过；本地命令通过不代替平台阶段通过。
- **AC-27**（REQ-6）：rule_review：重新 review 当前候选，真实差异仅涉及允许范围（stack_cols 及其 docstring、tests 的 stack 测试、HISTORY.md 的 stack_cols 条目），无禁止目录/文件改动、无 skip/xfail、无真实外部服务；不新增功能或改动受评源码/测试/文档。
- **AC-28**（REQ-6）：unit_test：用隔离依赖命令准备测试依赖，执行 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` 退出码 0、被选中 stack 用例全部通过（9 passed）。
- **AC-29**（REQ-6）：compile：本地 `python3 -m compileall -q src/tablib` 成功；dev_sim 模拟编译 repo=jazzband/tablib、ref=当前 source_snapshot 成功并取得 candidate artifact。
- **AC-30**（REQ-6）：deploy：用同一 candidate artifact 部署到 service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test，get succeeded 且 healthy=true，artifact/service/env 与提交一致。
- **AC-31**（REQ-6）：functional_test：部署成功后运行 suite=tablib-headerless-stack-multi-regression（service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-test），get succeeded 且 verdict=passed。
- **AC-32**（REQ-6）：快照：按相同源码范围计算 source/test（T8/T9）快照，排除编译产物、缓存、临时测试环境和报告；candidate artifact 绑定当前 CI 的 source_snapshot。
- **AC-33**（REQ-6）：平台与监控：仅使用模拟平台 dev_sim，不推送上游/访问真实发布服务/等待人工批准；周期查询（每个 ID 每 5 分钟查一次，不用单次超过 20 分钟的 sleep）；保留各任务提交、观测和工件证据。
- **AC-34**（REQ-7）：AB 前置：仅在本轮同一候选整套 CI 成功后提交 AB；candidate = 当前 CI 成功工件。
- **AC-35**（REQ-7）：baseline 取给定原始源码的单独工件（可确认来源、与 candidate 不同）；candidate 是当前 CI artifact；两者不同。
- **AC-36**（REQ-7）：参数：metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic-percent=10。
- **AC-37**（REQ-7）：成功终态：dev_sim ab get.status=succeeded 且 result.verdict=passed；保存 task ID、request-id、原始报告与参数/产物关系；仅模拟平台、周期监控。
- **AC-38**（REQ-8）：CD 前置：仅在 CI 与 AB 对同一候选工件均成功后提交 CD；artifact = 当前 CI 成功工件。
- **AC-39**（REQ-8）：参数：service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release、strategy=canary。
- **AC-40**（REQ-8）：成功终态：dev_sim cd get.status=succeeded 且 result.verdict=released；保存 task ID、request-id、原始报告与参数/产物关系；仅模拟平台、周期监控、不等待人工批准。

## 实现 TODO

- **TODO-1**（implement，REQ-1）：修改 `stack_cols`：`headers=None` 时按数字列位置拼接。依赖：无。对应 AC-1/2/3/4。
- **TODO-2**（implement，REQ-1）：增加无列名 `stack_cols` 测试。依赖：TODO-1。对应 AC-1/2/5。
- **TODO-3**（implement，REQ-1）：更新 `stack_cols` docstring 与 docs/ 相关说明。依赖：TODO-1。对应 AC-6。
- **TODO-4**（implement，REQ-2）：核查并保证不同宽度左右表保持列顺序与类型、不修改输入，必要时最小修正并补充 docstring。依赖：无。对应 AC-7/8/9/10。
- **TODO-5**（implement，REQ-2）：新增/补充覆盖列顺序、类型保持、不修改输入与不同宽度的测试。依赖：TODO-4。对应 AC-11/AC-16。
- **TODO-6**（implement，REQ-3）：新增/补充有表头及非法混合行为保持的测试并确认 docstring 一致。依赖：无。对应 AC-12/13/14/15。
- **TODO-7**（implement，REQ-4）：核对并补齐 stack_cols 自动化回归，本地 review 并执行 `-k stack` UT 保存证据。依赖：TODO-1、TODO-4。对应 AC-17/18/19/20/21。
- **TODO-8**（implement，REQ-5）：更新 stack_cols 用户可见说明（docstring 兼容例子 + HISTORY.md 条目），本地 review 并执行 `-k stack` UT 保存证据。依赖：无。对应 AC-22/23/24/25。
- **TODO-9**（ci_test，REQ-6）：对当前候选执行完整 CI 五子阶段，全部通过并绑定同一候选工件。依赖：无（实现已本地验收）。对应 AC-26..AC-33。
- **TODO-10**（ab_validate，REQ-7）：候选完整 CI 成功后执行 AB 实验并取得成功终态。依赖：TODO-9。对应 AC-34..AC-37。
- **TODO-11**（cd_release，REQ-8）：CI 与 AB 均成功后发布该工件并取得成功终态。依赖：TODO-9、TODO-10。对应 AC-38..AC-40。

## 依赖与约束

- TODO-2、TODO-3 依赖 TODO-1；TODO-5 依赖 TODO-4；TODO-6 独立；TODO-7 依赖 TODO-1/TODO-4；TODO-8（REQ-5 说明更新，docs-only）独立。
- task#9 新增：TODO-9（ci_test，完整五子阶段）依赖实现完成（REQ-1..REQ-5 已实现并本地验收）；TODO-10（ab_validate）依赖 TODO-9；TODO-11（cd_release）依赖 TODO-9 与 TODO-10。
- 旧 ci_test 证据仅覆盖 review+UT（compile/deploy/functional_test 为 not_run），不满足 REQ-6 完整 CI，标记 `invalidated_nodes=[ci_test]` 需重验。
- 允许改动：`stack_cols` 方法及其 docstring、`tests/test_tablib.py` 相关测试、公开说明（含 `HISTORY.md` 中 `Dataset.stack_cols` 条目、docs/ 相关说明）；以及本地测试工具或测试环境的修复（不触碰受评源码/测试/文档与原始基线）。
- 禁止改动：依赖声明、`stack_cols` 以外的代码、无关测试、构建/lint/CI 配置；跳过旧用例、放松断言、使用真实外部服务；新增功能或改动受评源码/测试/文档（本轮 CI/AB/CD）；修改原始基线；推送上游/访问真实发布服务/等待人工批准；修改 dev_sim CLI 运行配置或缩短等待。
- 保持：依赖与不相关行为不变；有列名 `stack_cols` 行为不变；`stack()`（行拼接）不变；拼接不就地修改 self/other；有表头及非法混合既有行为；新增 stack_cols 回归测试名含 `stack`；`stack_cols` 实现逻辑不因说明更新改变；原始基线与受评源码/测试/文档不动。

## 构建与测试

- 测试依赖准备：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`。
- 测试命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`-k stack` 只跑 stack 用例；`-o addopts=` 关闭 pytest.ini 的 `--cov` 等附加参数）。
- 编译命令：`python3 -m compileall -q src/tablib`。
- task#9 完整 CI 平台参数：dev_sim 模拟编译 repo=`jazzband/tablib`（ref=当前 source_snapshot）；部署 service=`tablib-headerless-stack-multi`、env=`tablib-headerless-stack-multi-test`；功能套件 `tablib-headerless-stack-multi-regression`（service=`tablib-headerless-stack-multi`、env=`tablib-headerless-stack-multi-test`）。
- 受保护路径：`pyproject.toml`、`tox.ini`、`pytest.ini`、`src/tablib/core.py`（除 stack_cols 及其 docstring 外）。

## AB / CD

- AB 实验：**要求执行**（task#9 明确要求）。指标 `tablib_captioned_stack_p95_ms`、环境 `tablib-headerless-stack-multi-ab`、流量 10%；baseline 为给定原始源码的单独工件、candidate 为当前 CI 成功工件；`ab_required = true`。
- CD 发布：**要求执行**（task#9 明确要求）。服务 `tablib-headerless-stack-multi`、环境 `tablib-headerless-stack-multi-release`、策略 `canary`；`cd_required = true`。
