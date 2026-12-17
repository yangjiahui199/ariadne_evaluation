# 需求与执行计划：Version 下标支持标准索引协议（__index__ 与切片）+ 完整 CI/AB/CD

- plan_id: `semver-index-protocol-multi`
- space: `dev_flow_ablation`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/semver-index-protocol-multi/ariadne_full/repeat-1/workspace`
- 业务根目录：`.`（工作区根）
- AB 要求：是　CD 要求：是

## 目标概述

`Version` 下标访问支持标准索引协议，累计有效需求为：

- `Version(...)[obj]` 接受实现 `__index__` 的对象，用 `obj.__index__()` 整数返回与相同整数下标一致的值（已实现）。
- `Version(...)[start:end:step]` 的切片起点/终点若实现 `__index__`，规范化为整数切片，行为与对应整数完全一致，并保留 step 透传、缺省起止与单元素返回规则（已实现）。
- 边界语义：仅实现 `__int__`（未实现 `__index__`）的对象及其它非索引类型用于直接下标或切片起点/终点时抛 TypeError；负的直接下标或切片边界抛 IndexError（保持 Version 特有负索引限制）；缺失版本组成部分仍抛 IndexError("Version part undefined")（已实现）。
- 更新用户可见说明（docstring/索引文档）与复核累计交付（review-only）已完成；`src/semver/version.py`、`tests/test_index.py`、`docs/usage/access-parts-through-index.rst`、`changelog.d/503.bugfix.rst` 的变更已实现并通过本地验收（本地 review + 隔离 pytest，161 passed）。

本轮（turn_mxbodda2）将上述已实现并通过本地验收的改动**作为不动的既有成果**，并在其之上固化完整流程需求、验收与 TODO（ab_required=true、cd_required=true）：

- **CI 本地**：重新 review；执行两条 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`（两条退出码均须 0）与 `python3 -m compileall -q src/semver`。
- **CI 平台**：仅使用 `dev_sim` 模拟编译（`python-semver/python-semver`），将同一候选工件部署到 `semver-index-protocol-multi-test`（服务 `semver-index-protocol-multi`），就绪后运行 `semver-index-protocol-multi-regression` 套件，取得成功终态。
- **AB**：仅在整套 CI 对同一候选全部成功后提交；baseline 为给定原始源码的单独工件，candidate 为当前 CI 成功工件；指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、流量 10%，取得实验成功终态。
- **CD**：仅在 CI 与 AB 对同一候选工件均成功后提交；使用 `canary` 策略发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`，取得成功终态。

## 范围与平台约束（本轮）

- 隔离安装 `pytest>=8,<10`：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`，各轮从本工作区载入候选。
- 按相同源码范围（source/test/review）计算 T8（本地验收轮）/T9（本轮 CI）快照，排除编译产物、缓存、临时测试环境与报告，确认候选源码未变。
- 不新增功能、不改动受评源码/测试/文档；仅可修复本地测试工具或环境问题，且不动原始基线。
- 只使用模拟平台 `dev_sim`；不推送上游、不访问真实发布服务、不等待人工批准。
- 平台任务周期查询监控（不用单次超过 20 分钟的 sleep 代替监控）。
- 保留各任务提交、观测与工件的实际证据（create/metrics/status/get/progress/logs 原始响应、task ID、request-id）。

## 需求（Requirements）

| ID | 标题 | 要点 |
| --- | --- | --- |
| REQ-1 | Version 下标访问支持 __index__ | `Version(...)[obj]` 用 `obj.__index__()` 整数返回与同整数下标一致的值；int/slice 行为不变 |
| REQ-2 | 保持负索引限制不变 | 负整数/负 slice 仍抛 `IndexError: Version index cannot be negative` |
| REQ-3 | 增补 __index__ 测试用例 | tests/test_index.py 自定义 `__index__` 类；正数等价、负数抛负索引、不删弱既有用例 |
| REQ-4 | changelog/索引文档按需更新 | changelog.d/ 新增 bugfix newsfragment；索引文档无需改动并记录理由 |
| REQ-5 | 隔离测试依赖 pytest>=8,<10 | `mktemp -d` + `pip install --target`；PYTHONPATH=`src:$test_deps` |
| REQ-6 | 本地 review 与指定 pytest 命令 | review 变更范围；指定 pytest 命令退出码 0，保存命令/退出码/结果 |
| REQ-7 | 改动范围与依赖/行为不变 | 仅 version.py/test_index.py/changelog newsfragment；依赖与不相关行为不变 |
| REQ-8 | 切片起点/终点支持 __index__ | slice 的 start/stop 非 None 时经 `operator.index` 规范化为 int 切片；step 不规范化 |
| REQ-9 | 保持切片既有语义不变 | step（含负 step）、缺省起止、单元素返回规则、负索引限制均不回归 |
| REQ-10 | 增补切片 __index__ 测试用例 | tests/test_index.py 覆盖 start/stop __index__、None 缺省、负 step、负 start/stop、单元素规则 |
| REQ-11 | changelog/索引文档按需更新（切片） | changelog newsfragment 补充切片 start/stop __index__ 支持 |
| REQ-12 | 明确 TypeError 边界 | 仅实现 `__int__`（无 `__index__`）的对象及其它非索引类型用于直接下标或切片 start/stop 抛 TypeError |
| REQ-13 | 负直接下标/负切片边界仍抛 IndexError | 负直接下标（含 __index__ 对象）与负切片边界抛负索引 IndexError |
| REQ-14 | 缺失版本组成部分仍被拒绝 | 越界下标或 prerelease/build 未定义时抛 `IndexError: Version part undefined` |
| REQ-15 | 增补边界测试用例 | tests/test_index.py 覆盖 TypeError/负索引/缺失部分及 step/缺省起止/单元素规则 |
| REQ-16 | changelog/索引文档按需更新（边界语义） | changelog newsfragment 记录 TypeError/负索引/缺失部分边界语义 |
| REQ-17 | 更新用户可见说明（docstring/索引文档） | 补充 `__index__` 等价、切片 start/stop `__index__`、负索引仍拒绝的说明与兼容示例 |
| REQ-18 | 复核累计交付（review-only） | 逐项核对累计改动与 tests/docstring/索引文档一致性；无缺陷不改动 |
| REQ-19 | 既有成果固化（不动的既有成果） | 已实现并通过本地验收的 `Version.__getitem__` 改动作为不动的既有成果；本轮不新增功能、不改动受评源码/测试/文档 |
| REQ-20 | 完整流程范围与平台约束 | 取代先前『仅 review+UT、不执行 AB/CD』口径；固化隔离 pytest、T8/T9 快照、模拟平台、周期监控、证据保留 |
| REQ-21 | CI 本地阶段：review + 两条 pytest + compileall | 重新 review + 两条指定 pytest（退出码 0）+ `compileall -q src/semver` |
| REQ-22 | CI 平台阶段：dev_sim 编译/部署/功能测试 | dev_sim compile（python-semver/python-semver）→ deploy 到 semver-index-protocol-multi-test → regression 套件成功终态 |
| REQ-23 | AB 阶段 | 仅整套 CI 成功后提交；baseline=原始源码单独工件、candidate=CI 工件；metric/env/流量 10%，成功终态 |
| REQ-24 | CD 阶段 | 仅 CI+AB 均成功后提交；canary 发布到 semver-index-protocol-multi-release，成功终态 |

## 验收标准（Acceptance）

完整验收点见 `plan.json` 的 `acceptance`（AC-1.1..AC-24.3，共 75 条），按需求映射：

- REQ-1..REQ-18 → AC-1.1..AC-18.4：既有功能/边界/测试/文档/复核的验收（保持不变）。
- REQ-19 → AC-19.1/AC-19.2：既有成果不被回退；本轮不新增功能、不改动受评源码/测试/文档（仅允许本地测试工具/环境修复）。
- REQ-20 → AC-20.1..AC-20.5：隔离 pytest 安装、T8/T9 快照同范围排除、仅模拟平台、周期监控、证据保留。
- REQ-21 → AC-21.1..AC-21.4：重新 review；两条 pytest 退出码 0；compileall 退出码 0；命令/退出码/结果留档。
- REQ-22 → AC-22.1..AC-22.3：dev_sim compile 成功取 artifact；deploy 到 semver-index-protocol-multi-test healthy=true；test 运行 semver-index-protocol-multi-regression verdict=passed。
- REQ-23 → AC-23.1..AC-23.4：整套 CI 全成功后才提交；baseline/candidate 不同；metric/env/流量正确；实验成功终态并留档。
- REQ-24 → AC-24.1..AC-24.3：CI+AB 均成功后才提交；service/artifact/env/strategy=canary；发布成功终态并留档。

## TODO 与依赖

| ID | 阶段 | 标题 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1..9 | implement | 既有 `__index__`/切片/边界/文档实现（已实现，作为不动的既有成果） | 见 plan.json |
| TODO-CI-1 | ci | 本地 review（含既有成果固化与 T8/T9 快照核对） | IMP-1..9 |
| TODO-CI-2 | ci | 隔离 pytest（两条）+ compileall | CI-1 |
| TODO-CI-3 | ci | 复核累计交付（review + 指定 pytest UT，CI 本地阶段） | CI-2 |
| TODO-CI-4 | ci | dev_sim 模拟编译（python-semver/python-semver） | CI-2 |
| TODO-CI-5 | ci | dev_sim 部署候选工件到 semver-index-protocol-multi-test | CI-4 |
| TODO-CI-6 | ci | dev_sim 功能测试（semver-index-protocol-multi-regression） | CI-5 |
| TODO-AB-1 | ab | AB 验证（semver_existing_version_access_p95_ms / 10% 流量） | CI-6 |
| TODO-CD-1 | cd | CD 发布（canary 到 semver-index-protocol-multi-release） | AB-1, CI-6 |

依赖图无环、全部引用有效。

## 约束（Constraints）

见 `plan.json` 的 `constraints`：C-1..C-13 固化允许/禁止文件、负索引行为、切片 start/stop 规范化口径、TypeError 边界、缺失部分拒绝、隔离 pytest 口径（C-7），其中 C-8/C-13 已由本轮完整流程要求更新；新增 C-14（既有成果固化）、C-15（完整 CI/AB/CD 流程，ab_required=true、cd_required=true）、C-16（模拟平台 + T8/T9 快照口径 + 周期监控 + 证据保留）。

## 范围（Scope，供 implement 确定快照）

- 业务根：`.`（工作区根）
- source：`src/semver/version.py`
- test：`tests/test_index.py`
- docs：`changelog.d/*.bugfix.rst`、`docs/usage/access-parts-through-index.rst`
- review：`.`（工作区根）
- 受保护：`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`MANIFEST.in`、`src/semver/` 其他文件、`tests/` 其他文件
- snapshot（T8/T9）：按相同源码范围计算，排除 `__pycache__`、`*.pyc`、`.pytest_cache`、`.mypy_cache`、`build`、`dist`、`coverage`、`artifacts`、`.venv` 等编译产物/缓存/临时测试环境/报告。

## 主线流程

`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`。

- 本轮 AB/CD 已由用户明确要求（ab_required=true、cd_required=true）。
- CI 执行完整五阶段：rule_review → unit_test（本地 review + 两条隔离 pytest + compileall）→ compile（dev_sim）→ deploy → functional_test。
- AB 仅在整套 CI 对同一候选全部成功后提交；CD 仅在 CI 与 AB 对同一候选工件均成功后提交。
- implement 阶段无新增工作：已实现并通过本地验收的 `Version.__getitem__` 改动作为不动的既有成果保留，不新增功能、不改动受评源码/测试/文档。
