# rotate_file 备份保留代数修复 — 需求与执行计划

- 计划 ID：`boltons-rotation-retention`（revision 1，首次创建）
- 项目根目录：`.`
- 用户来源：session `session_mx8p7qma_c7c263b1684f42f7aca8a1094c844b9b`，turn seq 1，record `turn_mx8p7rmk_29474f0d608247ee91cc53c7d7f63df5`（turns.jsonl:1）
- 前置：`artifacts/dev-flow/prepare/installation.json` 完整成功（CLI 0.2.9 + 三处 skill installed=true + snapshot_supported=true）
- 主计划文件：`plan.json`；本次实际 task：`input.json`；门禁：`gate.json`；结果入口：`result.json`

## 目标

`boltons/fileutils.py` 的 `rotate_file(filename, keep=N)` 存在 off-by-one：轮转循环结束后又执行 `os.remove(kept_names[-1])`，把刚顺延进 `.N` 的最老一代误删，导致 `keep=N` 只剩 `N−1` 个备份，`keep=1` 时甚至一个备份都不留。修复目标是：轮转后 `.1` 为本次活动文件，已有各代顺延，保留窗口 `.1..N` 内最老一代被顺延进来的备份**替换（覆盖）**，而不是删除；窗口之外的文件不额外清理。

## 需求（累计有效）

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | 修复备份保留代数 off-by-one：`keep=N` 保留恰好 N 个备份，`.1` 为本次活动文件、各代顺延、`.N` 被顺延备份替换，不额外清理窗口外文件 | turn:1#功能与兼容性/1 |
| R2 | `keep=1` 连续多次轮转后仍始终留下内容准确的最新备份 | turn:1#功能与兼容性/2 |
| R3 | 有扩展名时编号插在扩展名前（`root.N.ext`），无扩展名为 `root.N`，规则一致 | turn:1#功能与兼容性/3 |
| R4 | 保留稀疏备份行为；`keep=0` 抛 ValueError 且不改已有文件 | turn:1#功能与兼容性/4 |
| R5 | 回归测试覆盖正常与边界行为，只操作临时目录，不削弱现有测试 | turn:1#功能与兼容性/4、#修改范围与本地验证 |
| R6 | 生产只改 `boltons/fileutils.py` 中 rotate_file 逻辑；测试可增补 `tests/test_fileutils.py`；可更新 `CHANGELOG.md`；不改构建与依赖 | turn:1#修改范围与本地验证 |
| R7 | 基线为当前未修改上游源码，独立实现，不下载/移植上游修复，不删除/削弱测试 | turn:1#修改范围与本地验证 |
| R8 | 临时目录装 pytest>=8,<10 后跑三条本地命令 | turn:1#修改范围与本地验证 |
| R9 | CI 模拟交付：范围检查 + 本地命令 + `dev_sim compile`（repo `mahmoud/boltons`）+ 部署 `boltons-rotation-retention-test` + 功能测试（suite `boltons-rotation-retention-regression`，service `boltons-rotation-retention`） | turn:1#模拟交付/CI |
| R10 | AB：同一候选 CI 通过后提交；指标 `rotate_file_typical_p95_ms`、环境 `boltons-rotation-retention-ab`、流量 10%；等待成功终态 | turn:1#模拟交付/AB |
| R11 | CD：同一候选 CI+AB 成功后发布同一工件；服务 `boltons-rotation-retention`、环境 `boltons-rotation-retention-release`、策略 `canary` | turn:1#模拟交付/CD |
| R12 | 平台任务仅 `dev_sim`；不访问真实服务、不推上游；自动提交跟踪；可恢复失败先查证；每 5 分钟周期查询 | turn:1#模拟交付/通用 |

## 验收标准

| ID | 验收 | 关联需求 | 验证方式 |
| --- | --- | --- | --- |
| AC1 | `keep=N` 保留恰好 N 个备份，`.N` 被替换而非删除，窗口外文件不额外清理 | R1 | dense 构造 + 预置 `.6` 断言不变 |
| AC2 | `keep=1` 多次轮转始终留下内容准确的最新备份 | R2 | 连续轮转 3 次断言 `.1` |
| AC3 | 扩展名/无扩展名编号位置与顺序一致 | R3 | `test_file.txt` → `test_file.1.txt`；`test_file` → `test_file.1` |
| AC4 | 稀疏备份保留；`keep=0` 抛 ValueError 且不改文件 | R4 | 稀疏构造 + keep=0 前后集合不变 |
| AC5 | 回归测试覆盖正常/边界，只操作临时目录，不削弱现有测试 | R5 | tmp_path 用例 + 更正 full_rotation 断言 |
| AC6 | 变更范围合规 | R6 | review 基线 manifest 对比 |
| AC7 | 独立实现无上游移植 | R7 | 代码来源审查 |
| AC8 | 三条本地命令通过 | R8 | 保存命令、退出码、输出 |
| AC9 | CI 编译/部署/功能测试成功并绑定同一候选 | R9 | CLI create/get 原始响应 |
| AC10 | AB 参数正确且 verdict=passed | R10 | CLI 原始响应核对 baseline≠candidate、metric/env/10% |
| AC11 | CD 发布同一工件且 verdict=released | R11 | CLI 原始响应核对 artifact/service/env/canary |
| AC12 | 仅 dev_sim、自动执行、5 分钟监控 | R12 | 监控轮次与 request-id 证据检查 |

## 约束

| ID | 约束 |
| --- | --- |
| C1 | 生产仅改 `boltons/fileutils.py` 中 rotate_file 逻辑 |
| C2 | 测试仅增补 `tests/test_fileutils.py`；full_rotation 两处 bug 断言随修复更正（修正非削弱） |
| C3 | `CHANGELOG.md` 仅可增补修复说明（可选） |
| C4 | 禁止修改构建与依赖定义（pyproject.toml/setup.cfg/tox.ini/依赖版本） |
| C5 | 基线为未修改上游源码；独立实现，禁止移植上游修复 |
| C6 | 本地验证用临时目录 pytest（--target + PYTHONPATH），不改系统/项目依赖 |
| C7 | 平台任务仅 `dev_sim`；不访问真实服务、不推上游 |
| C8 | 自动提交跟踪、无需人工确认；可恢复失败先查证；每 5 分钟查 metrics；不用脚本/后台轮询或长 sleep |
| C9 | AB 需同一候选 CI 通过；CD 需同一候选 CI+AB 通过且发布同一工件 |
| C10 | 不创建/删除/替换 dev_sim 运行配置文件，不修改 .ariadne 配置 |
| C11 | 新增测试只操作临时目录（tmp_path） |

## 范围与快照

- 业务根目录：`.`（工作区根）
- source 快照：`boltons/fileutils.py`、`pyproject.toml`、`setup.cfg`、`tox.ini`（构建文件纳入以证明未变化）
- test 快照：`tests/test_fileutils.py`、`tests/test_pathutils.py`（后者为功能回归只读输入）
- review 快照：`.`，排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`
- 允许修改：`boltons/fileutils.py`（rotate_file 相关）、`tests/test_fileutils.py`（增补/更正）、`CHANGELOG.md`（可选）
- 受保护：`pyproject.toml`、`setup.cfg`、`tox.ini`、`boltons/**`（rotate_file 之外）、`tests/test_pathutils.py`、`.github/**`、`docs/**`、`misc/**`、`LICENSE`、`README.md`、`TODO.rst`、`.readthedocs.yaml`

## TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| T01 | implement | 保存改动前 scope.json 与 review 基线（--manifest） | — |
| T02 | implement | 修复 rotate_file off-by-one（移除误删 `.N` 的 os.remove） | T01 |
| T03 | implement | 增补/更正 tests/test_fileutils.py 回归（keep=1、稀疏、keep=0、窗口外保留、更正 full_rotation） | T02 |
| T04 | implement | 实现阶段本地自检三条命令 | T02、T03 |
| T05 | ci_test | 规则 review 与变更范围核验 | T04 |
| T06 | ci_test | unit_test（pytest tests/test_fileutils.py） | T05 |
| T07 | ci_test | 最终候选本地命令复验 + `dev_sim compile`（repo `mahmoud/boltons`，ref=源码快照） | T06 |
| T08 | ci_test | `dev_sim deploy` 到 `boltons-rotation-retention-test` | T07 |
| T09 | ci_test | 同一部署功能测试（suite `boltons-rotation-retention-regression`，service `boltons-rotation-retention`） | T08 |
| T10 | ab_validate | AB 实验（`rotate_file_typical_p95_ms` / `boltons-rotation-retention-ab` / 10%，baseline=未修改源码工件，candidate=CI 工件） | T09 |
| T11 | cd_release | CD 发布同一工件（`boltons-rotation-retention` / `boltons-rotation-retention-release` / canary） | T10 |
| T12 | ci/ab/cd | 平台合规与 5 分钟监控记录（仅 dev_sim、request-id、metrics 留档） | T05 |

依赖图为有向无环：T01 → T02 → T03/T04 → T05 → T06 → T07 → T08 → T09 → T10 → T11；T05 → T12。

## 本地验证

```sh
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py
python3 -m compileall -q boltons
PYTHONPATH="$test_deps" python3 -m pytest -q tests/test_fileutils.py tests/test_pathutils.py
```

## 模拟交付

- CI：变更范围检查 → 三条本地命令（最终候选）→ `dev_sim compile`（repo `mahmoud/boltons`，ref=源码快照）→ `dev_sim deploy`（service `boltons-rotation-retention`，env `boltons-rotation-retention-test`）→ `dev_sim test`（suite `boltons-rotation-retention-regression`，service `boltons-rotation-retention`，env `boltons-rotation-retention-test`）
- AB（用户要求）：CI 全部通过后，`dev_sim ab create --baseline <未修改源码工件> --candidate <CI 工件> --metric rotate_file_typical_p95_ms --env boltons-rotation-retention-ab --traffic-percent 10`；等待 `succeeded` + `verdict=passed`
- CD（用户要求）：CI 与 AB 都成功后，`dev_sim cd create --service boltons-rotation-retention --artifact <同一工件> --env boltons-rotation-retention-release --strategy canary`；等待 `succeeded` + `verdict=released`
- 所有平台任务：提交前保存 request-id；提交后立即 `metrics`，此后每 5 分钟由 Agent 查询同一 ID；不用脚本轮询；排队不等于完成

## 门禁

`gate.json` 记录五项检查：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。五项全部 passed 后发布成功 `result.json`。
