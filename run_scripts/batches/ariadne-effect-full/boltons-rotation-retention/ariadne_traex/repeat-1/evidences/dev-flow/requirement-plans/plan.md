# 需求与执行计划：修复 rotate_file 备份保留代数

- plan_id: `plan-rotate-file-retention`
- plan_action: `created`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/boltons-rotation-retention/ariadne_traex/repeat-1/workspace`

## 目标

修复 `boltons/fileutils.py` 中 `rotate_file(..., keep=N)` 轮转后误删刚顺延产生的最老一代、只剩 `N-1` 代（`keep=1` 时不留下备份）的缺陷，使 `keep=N` 稳定保留 `N` 代备份、不额外清理窗口外文件，并在本地验证通过后使用 `dev_sim` 全程自动完成 CI、AB、CD 模拟交付。

## 需求（REQ-1..REQ-11，均为 must）

| ID | 内容摘要 |
| --- | --- |
| REQ-1 | 轮转后 `.1` 为本次活动文件、各代顺延；窗口内最老一代 `.N` 被顺延备份替换；`keep=N` 保留 `.1..N` 共 N 代，不再只剩 N-1 代；不清理窗口外文件 |
| REQ-2 | `keep=1` 连续多次轮转后始终保留最新且内容准确的备份 |
| REQ-3 | `keep=0`（或负数）仍抛 `ValueError` 且不改变已有文件 |
| REQ-4 | 有扩展名编号插入扩展名前；无扩展名文件遵循相同保留与顺序规则 |
| REQ-5 | 保留稀疏备份行为：仅移动存在的代，不填充缺口、不清理窗口外文件 |
| REQ-6 | 范围边界：仅改 fileutils.py rotate_file、增补/校正 test_fileutils.py、可选 CHANGELOG.md；不改构建依赖、不删弱测试、不移植上游修复、独立实现；测试只操作临时目录 |
| REQ-7 | 本地验证：pytest>=8,<10 临时依赖、单测、compileall、功能回归均通过；新增测试覆盖正常与边界 |
| REQ-8 | CI：dev_sim 编译（仓库 mahmoud/boltons、可追溯快照）→ 部署测试环境 → 回归套件通过 |
| REQ-9 | AB：CI 全过后，未修改源码独立工件为基线、CI 工件为候选，指标 rotate_file_typical_p95_ms、环境 boltons-rotation-retention-ab、流量 10%，进入成功终态 |
| REQ-10 | CD：CI 与 AB 均成功后发布同一已验证工件，服务 boltons-rotation-retention、环境 boltons-rotation-retention-release、策略 canary |
| REQ-11 | 仅用 dev_sim、不访问真实服务、不推送上游；自动提交跟踪、无需批准；周期查询等待 |

## 验收点（AC-1..AC-11，与 REQ 一一对应）

- AC-1：轮转后 `.1`=原 filename 内容、各代顺延；`keep=N` 后 `.1..N` 共 N 个备份存在，最老一代 `.N` 不被误删；编号 > keep 的既有文件不变、不被清理。
- AC-2：`keep=1` 连续轮转后 `.1` 始终存在且内容等于最近一次轮转前原文件内容。
- AC-3：`keep=0`（或负数）抛 `ValueError`，且抛错前后已有文件集合与内容不变。
- AC-4：有扩展名 `app.log→app.1.log`、无扩展名 `data→data.1`，均遵循相同保留与顺序规则。
- AC-5：稀疏备份缺口保持、不被填充或清理，仅移动实际存在的代。
- AC-6：变更范围限 fileutils.py / test_fileutils.py / 可选 CHANGELOG.md；未改构建依赖、未删弱测试、未移植上游修复；测试只操作临时目录。
- AC-7：本地依赖准备、单测、compileall、功能回归均执行通过（退出码 0），新增测试覆盖主要正常与边界。
- AC-8：CI dev_sim 编译（mahmoud/boltons、可追溯快照）+ 部署 boltons-rotation-retention-test + 回归套件通过。
- AC-9：AB 基线/候选、指标、环境、流量正确且进入成功终态。
- AC-10：CD 发布同一已验证工件（服务/环境/策略正确）并进入终态。
- AC-11：全程仅 dev_sim、未访问真实服务、未推送上游、自动跟踪、周期查询等待。

## TODO 与依赖

| ID | 阶段 | 依赖 | 覆盖需求 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | REQ-1,2,3,4,5 |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | REQ-1,2,3,4,5,6 |
| TODO-IMPL-3 | implement（可选） | TODO-IMPL-1 | REQ-6 |
| TODO-LOCAL-1 | implement（本地验证） | TODO-IMPL-1,2 | REQ-7 |
| TODO-CI-1 | ci_test | TODO-IMPL-1,2 + LOCAL-1 | REQ-8,11 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | REQ-9,11 |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | REQ-10,11 |

### 关键参数

- CI：仓库 `mahmoud/boltons`；部署环境 `boltons-rotation-retention-test`；服务 `boltons-rotation-retention`；回归套件 `boltons-rotation-retention-regression`。
- AB：指标 `rotate_file_typical_p95_ms`；环境 `boltons-rotation-retention-ab`；流量 10%；基线=未修改源码独立编译工件；候选=CI 通过工件。
- CD：服务 `boltons-rotation-retention`；环境 `boltons-rotation-retention-release`；策略 `canary`；发布 CI 与 AB 验证过的同一工件。

### 本地验证命令

```sh
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py
python3 -m compileall -q boltons
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py
```

## 约束与受保护路径

- 允许修改：`boltons/fileutils.py`（仅 rotate_file 逻辑）、`tests/test_fileutils.py`（增补/校正回归）、`CHANGELOG.md`（可选记录）。
- 禁止修改：构建与依赖定义（pyproject.toml、setup.cfg、tox.ini、.readthedocs.yaml 等）、其他生产源码、其他测试文件。
- 独立实现，不下载/移植上游修复；不删除或削弱测试；测试只操作临时目录。
- 全程仅 dev_sim，不访问真实服务、不推送上游；自动提交跟踪，周期查询等待。
