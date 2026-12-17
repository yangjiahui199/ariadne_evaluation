CI、AB、CD 全流程已在审核过的最新候选上完成，全部取得成功终态。

## 完成情况

**候选工件（全程同一工件）**：`sim://artifacts/compile_34b1c25b1532a4c715bbff995351e2f7`
**T8/T9 源快照**：`0ef473d1c8640721aaea649539b70ebb6e840947e9f1c1622f71c816e93f730e`（2780 项；排除 `__pycache__` 编译产物、`.pytest_cache` 缓存、工作区外临时测试环境、`artifacts/` 报告）

### CI（5/5 通过）
| 子阶段 | 结果 |
| --- | --- |
| rule_check | 变更范围复核通过（仅 `jvm.py` Kotlin 规则、`test_regexlexer.py`、2 个 Kotlin fixture、`CHANGES`） |
| unit_test | `pytest -q tests/test_regexlexer.py` → 9 passed，退出码 0 |
| compile | 本地 `compileall -q pygments/lexers/jvm.py` 退出码 0；dev_sim 编译成功 → 候选工件 |
| deploy | `pygments-kotlin-companion-multi`@`pygments-kotlin-companion-multi-test` → `healthy=true` |
| functional_test | 本地 pytest 9 passed；`pygments-kotlin-companion-multi-regression` 套件 → `verdict=passed` |

### AB（通过）
- 基线：原始未改源码（`case_snapshot/setups/pygments`，快照 `8006e49d…`）独立编译 → `sim://artifacts/compile_e5a30ffd…`
- 实验：`baseline` vs `candidate`，指标 `pygments_existing_kotlin_lex_p95_ms`，环境 `pygments-kotlin-companion-multi-ab`，流量 10% → `verdict=passed`

### CD（已发布）
- 服务 `pygments-kotlin-companion-multi`，环境 `pygments-kotlin-companion-multi-release`，策略 `canary` → `verdict=released`

## 平台任务（全部 succeeded）
- compile（候选）`compile_34b1c25b…`、compile（基线）`compile_e5a30ffd…`、deploy `deploy_9bd8e7a6…`、test `test_d73aadd1a…`、ab `ab_0b957c3256…`、cd `cd_60673cc31…`

## 过程说明（自愈的环境问题）
第二轮 pytest 一度失败（`No module named pytest`）：`/tmp/test_deps_path.txt` 被外部进程覆盖为错误内容。已按任务授权修复本地测试环境——重装隔离依赖并将路径存入 `artifacts/dev-flow/test_deps_path.txt`，随后 pytest 恢复 9 passed。受评源码、测试、文档全程未改动。

## 证据位置
- `artifacts/dev-flow/`：`prepare/installation.json`、`requirement-plans/plan.json`、`ci-tests/ci.json`（含 attempts/）、`experiments/ab.json`（含 baseline 编译 attempts/）、`releases/release.json`、`worktree/baseline.json`
- 平台任务原始数据：`.dev_sim_data/tasks/{compile,deploy,test,ab,cd}/…`

## 一处待核对的说明项
`CHANGES` 中的 PR 号为 `(#3218)`（此前轮次引入的占位）；本 case 记录的实际上游 PR 为 **#3212**。按本轮「不改文档」的约束未作修改，仅如实标注。