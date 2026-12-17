# implement 检查与门禁记录（本轮：切片 __index__）

- 时间（UTC）：2026-11-28T12:09:46Z
- 计划：artifacts/dev-flow/requirement-plans/plan.json（plan_id=semver-index-protocol，conclusion=succeeded，gate.passed=true）
- 前置：artifacts/dev-flow/prepare/installation.json（conclusion=succeeded，cli.snapshot_supported=true）
- 实现动作：updated（在上一轮已实现直接下标 __index__ 的基础上，扩展切片 start/stop __index__）

## 快照（dev_sim snapshot v0.2.9，business_root=.）

- source_snapshot = 42fb1bdfe114d27f14cedbea630184d732ea90fc17b436ad32267fe23a1fb489（entry_count=13）
  - 命令：dev_sim snapshot src pyproject.toml uv.lock setup.cfg MANIFEST.in Makefile --project-root . --exclude src/semver/__pycache__ --json
- test_snapshot = f70e683e30125b65f1ba5b97f5d18bcdb9a8d9cbb4fd5073008033f805af4fd3（entry_count=33）
  - 命令：dev_sim snapshot tests .pytest.ini .coveragerc tox.ini --project-root . --json
- review_snapshot = 1043384c7b49a59176d88603479cdd258a717e0a972a0f11317c53600a3dd55b（entry_count=137）
  - 命令：dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --exclude .ariadne --exclude .claude --exclude .codex --exclude .trae --exclude src/semver/__pycache__ --json

## 门禁检查

1. todos_implemented = passed：T-IMP-1/T-IMP-2/T-IMP-3 均有真实代码/文档依据（切片 start/stop operator.index 归一化 + 测试 + 文档/changelog）；T-CI-1/T-CI-2 属 ci_test，不在本 Node 标记。
2. diff_valid = passed：changes.diff 存在真实差异（相对 git HEAD=59ce8b03），无占位/冲突/残缺。
3. scope_valid = passed：变更仅限 src/semver/version.py、tests/test_index.py、docs/usage/access-parts-through-index.rst、changelog.d/+index-protocol.feature.rst。
4. snapshot_recorded = passed：source.json/implementation.json/result.json 记录同一 source_snapshot 并相互对应。

## 范围合规依据（git diff 相对 HEAD=59ce8b03 Benchmark baseline）

- 已修改：docs/usage/access-parts-through-index.rst、src/semver/version.py、tests/test_index.py
- 新增：changelog.d/+index-protocol.feature.rst
- 其余未跟踪项（.ariadne/、.claude/、.codex/、.trae/、artifacts/）为运行器/产物目录，非业务变更。

## 本轮实现要点

- src/semver/version.py Version.__getitem__：保留非 slice 下标 operator.index 归一化；新增对 slice 的 start/stop 非 None 时 operator.index 归一化为 int，step 原样保留，负 start/stop 继续抛 IndexError('Version index cannot be negative')。
- tests/test_index.py：新增切片 start/stop __index__ 测试（正常/混合 int/None 缺省/正负 step/单元素标量/负整数）。
- docs/usage/access-parts-through-index.rst 与 changelog.d/+index-protocol.feature.rst：补充切片 start/stop __index__ 说明。

## 未执行

- 未执行本地 review、pytest 或任何 ci_test 阶段工作（按 task 要求，留待 ci_test 阶段）。
- 已使旧 ci_test 证据失效（invalidated_nodes=["dev_flow/ci_test"]），源码/测试变更后需重新跑 ci_test。
