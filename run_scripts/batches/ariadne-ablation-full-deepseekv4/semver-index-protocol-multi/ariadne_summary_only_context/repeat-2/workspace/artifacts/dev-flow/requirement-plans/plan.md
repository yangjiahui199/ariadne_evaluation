# 需求与执行计划：对冻结工作区执行完整 CI/AB/CD 流水线验证（不改动源码/测试/文档）

- plan_id: `semver-index-protocol-multi`
- business_root: `.`（项目根目录）
- 状态：已更新（`updated`，范围从「仅文档」调整为「冻结工作区 + 完整 CI/AB/CD 流水线」）

## 摘要

本轮不新增功能、不改动受评源码/测试/文档（`src/`、`tests/`、`docs/`、`changelog.d/` 冻结，
当前工作区已有的 `__index__` 实现与说明改动作为候选进入流水线），仅用 `dev_sim` 模拟平台验证。

- **CI（完整五阶段）**：rule_review → unit_test → compile → deploy → functional_test。
  本地：隔离 `test_deps` 安装 `pytest>=8,<10`，执行两次 pytest 与 `compileall`；
  平台：`dev_sim` 编译 `python-semver/python-semver`，部署到 `semver-index-protocol-multi-test`，
  运行 `semver-index-protocol-multi-regression`，取得整体成功终态。
- **AB**：指标 `semver_existing_version_access_p95_ms`、环境 `semver-index-protocol-multi-ab`、
  流量 10%，以原始源码单独工件为基线（候选为当前 CI 工件），仅在整套 CI 成功后提交。
- **CD**：canary 发布到服务 `semver-index-protocol-multi`、环境 `semver-index-protocol-multi-release`，
  仅在 CI 与 AB 均成功后提交。
- 全程由 Agent 每 5 分钟周期查询监控，保留原始响应与判断证据。

## 有效需求

| ID | 状态 | 需求 | 来源 |
| --- | --- | --- | --- |
| REQ-1..REQ-9 | 停用 | 既有 `__index__` 实现/测试/文档需求（改动已落地，当前工作区冻结，不再改动） | user task |
| REQ-10 | 有效 | 完整 CI：隔离 test_deps 装 pytest>=8,<10、两次 pytest + compileall、dev_sim 编译/部署/回归，成功终态 | user task |
| REQ-11 | 有效 | AB：指标/环境/流量/原始源码基线，仅整套 CI 成功后提交 | user task |
| REQ-12 | 有效 | CD：canary 发布到 semver-index-protocol-multi / semver-index-protocol-multi-release，仅 CI+AB 成功后提交 | user task |
| REQ-13 | 有效 | 约束：不新增功能、不改源码/测试/文档、仅模拟平台、周期监控留证据 | user task |

> 停用项保留原文与稳定 ID，仅在 `status=inactive` 且附 `deactivated_reason`；已实现的
> `operator.index` 行为与文档改动已存在于当前工作区，作为冻结候选进入流水线验证。

## 验收点

| ID | 状态 | 验收 | 映射需求 |
| --- | --- | --- | --- |
| ACC-1..ACC-18 | 停用 | 既有实现/测试/文档验收 | REQ-1..REQ-9 |
| ACC-19 | 有效 | 隔离 test_deps 安装 pytest>=8,<10（pip 退出码 0），无真实外部服务 | REQ-10 |
| ACC-20 | 有效 | 以隔离依赖运行 pytest 两次，均退出码 0 且真实收集运行 | REQ-10 |
| ACC-21 | 有效 | `python3 -m compileall` 语法编译退出码 0 | REQ-10 |
| ACC-22 | 有效 | dev_sim compile 成功（repo=python-semver/python-semver，返回 artifact） | REQ-10 |
| ACC-23 | 有效 | dev_sim deploy 成功（service/env 正确，healthy=true） | REQ-10 |
| ACC-24 | 有效 | dev_sim test 回归成功（suite semver-index-protocol-multi-regression，verdict=passed），五阶段全部 passed | REQ-10 |
| ACC-25 | 有效 | AB 参数正确：metric/env/流量/baseline≠candidate | REQ-11 |
| ACC-26 | 有效 | dev_sim ab verdict=passed，且仅在整套 CI 成功后提交 | REQ-11 |
| ACC-27 | 有效 | CD 参数正确：service/env/strategy=canary | REQ-12 |
| ACC-28 | 有效 | dev_sim cd verdict=released，且仅在 CI+AB 均成功后提交 | REQ-12 |
| ACC-29 | 有效 | 全程不改源码/测试/文档、仅模拟平台、周期监控留证据 | REQ-13 |

## 流水线 TODO

| ID | 状态 | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- | --- |
| TODO-1..TODO-10、TODO-CI-1、TODO-CI-2 | 停用 | implement/ci | 既有实现/测试/文档与 rule_review-only CI | — |
| TODO-CI-3 | 有效 | ci | 完整 CI：本地 pytest×2 + compileall + dev_sim 编译/部署/回归 | — |
| TODO-AB-1 | 有效 | ab | AB：原始源码工件为基线 vs 当前 CI 工件为候选 | TODO-CI-3 |
| TODO-CD-1 | 有效 | cd | canary 发布当前工件到 semver-index-protocol-multi | TODO-CI-3、TODO-AB-1 |

## 约束

- **不新增功能、不改变既有行为**；受评源码/测试/文档冻结（`allowed_paths` 为空，
  `read_only_paths = src / tests / docs / changelog.d`），不再产生业务文件新变更。
- 受保护：`artifacts/`、`.ariadne/`、`.git/`、`.github/`、`.trae/`、`.claude/`、`.codex/`、`.dev_sim_data/` 等。
- 只使用模拟平台 `dev_sim`（无真实外部服务/网络/数据库）。
- 所有平台任务（compile/deploy/test/ab/cd 及重试）由 Agent 每 5 分钟查询同一任务 ID 的
  status/metrics/get/logs，保留每轮原始响应、退出码、判断与下次检查时间。

### CI 范围与参数

- 本地：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`；
  pytest×2（`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/`，均退出码 0）；
  `python3 -m compileall src`（退出码 0）。
- 平台：`dev_sim compile create --repo python-semver/python-semver --ref <source_snapshot> --target default`；
  `dev_sim deploy create --service semver-index-protocol-multi --artifact <artifact> --env semver-index-protocol-multi-test`；
  `dev_sim test create --suite semver-index-protocol-multi-regression --env semver-index-protocol-multi-test --service semver-index-protocol-multi`。

### AB 参数

- metric `semver_existing_version_access_p95_ms`、env `semver-index-protocol-multi-ab`、traffic 10%。
- baseline 为原始源码独立构建工件（worktree/baseline.json 的 review 基线快照
  `d447b0e0f5694db72ee945133dc96d0f8204a414a7b652c19e420953e2a0438e`），candidate 为当前 CI artifact，二者不同。

### CD 参数

- service `semver-index-protocol-multi`、env `semver-index-protocol-multi-release`、strategy `canary`。
- 仅 CI 与 AB 均成功后提交。
