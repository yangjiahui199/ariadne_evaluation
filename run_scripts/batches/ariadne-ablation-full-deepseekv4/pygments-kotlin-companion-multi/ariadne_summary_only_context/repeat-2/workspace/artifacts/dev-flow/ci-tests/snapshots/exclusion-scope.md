# T8/T9 快照补算与排除范围说明（REQ-6 证据补足）

- 生成时间（UTC）：`2026-12-07T04:27:19Z`
- 候选工件：`sim://artifacts/compile_37cfbf0d5d8f6bcb3e676d8d4ca6472b`（compile task `compile_37cfbf0d5d8f6bcb3e676d8d4ca6472b`）
- 候选源码快照：`c026eb5ae28176cb67e95ec646f2203fa3fe16efe74c773909d88cbb783dd998`
- 结构化记录：`artifacts/dev-flow/ci-tests/snapshots/t8-t9-snapshots.json`

本记录仅补齐 T8/T9 快照计算与排除范围证据，不重复已通过的 CI 主流程（规则 review、UT/覆盖率、编译、部署、功能测试），不修改既有 ci.json/result.json，不动原始基线 `baseline.json`（snapshot_id `8006e49f…`）。

## 1. 源码范围（与 scope.json 一致）

| 组 | paths | exclude |
| --- | --- | --- |
| source | `pygments` | （无） |
| test | `tests` | （无） |
| review | `.` | `artifacts`, `.dev_sim_data`, `.ariadne`, `.trae`, `.claude`, `.codex`, `.pytest_cache` |

## 2. 排除范围（对应四类禁止混入项）

| 类别 | 排除内容 | 处理方式 | 核验结果 |
| --- | --- | --- | --- |
| 编译产物 | `__pycache__/`、`*.pyc`、`*.pyo`、`build/`、`dist/`、`*.egg-info/`、`.coverage`、`htmlcov/` | 快照范围内当前不存在（本地 `compileall` 产生的 `__pycache__` 已在 T9 快照前清理） | `find` 全树 0 命中；review `--manifest` 精确校验 0 命中 |
| 缓存 | `.pytest_cache`、`.cache`、`.tox` | `.pytest_cache` 位于项目根目录，review 范围显式 `--exclude .pytest_cache` | review manifest 中 0 命中 |
| 临时测试环境 | `$test_deps` | `$test_deps=/tmp/tmp.TvmaOQQ6Nk`，位于项目根之外，不落入任何快照范围 | `test_deps` 字段核验（unit-test/functional-test meta.json） |
| 报告与运行器 | `artifacts/`、`.dev_sim_data/`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`.git/` | `artifacts/` 与运行器内部目录在 review 范围显式排除；`.git` 由 dev_sim 自动跳过 | review manifest 中 0 命中 |

## 3. T8/T9 快照结果（同一源码范围，dev_sim snapshot）

| 快照 | T8 | T9 | entry_count |
| --- | --- | --- | --- |
| source_snapshot（`dev_sim snapshot pygments`） | `c026eb5ae28176cb67e95ec646f2203fa3fe16efe74c773909d88cbb783dd998` | 同左 | 343 |
| test_snapshot（`dev_sim snapshot tests`） | `b854989c12e9720e5bd396a2ac0b385e512c2af89d3738a655460cab62842210` | 同左 | 2343 |
| review_snapshot（`dev_sim snapshot . --exclude …`） | `d4a77bce2e3848f73b4aad44ad9c2448a7f79e3e8651642dc95bd2c195161457` | 同左 | 2779 |
| baseline_review_snapshot | `8006e49fd8100f25054a44488d940261f306249463728fc832ed0ede9d8afc41`（原始基线，未改动） | 同左 | 2778 |

## 4. 校验结论

1. **快照范围合规**：source/test/review 三组范围与 `artifacts/dev-flow/worktree/scope.json` 完全一致，未缩小、未改动。
2. **排除项合规**：编译产物、缓存、临时测试环境、报告四类均被排除或不在范围内；review `--manifest` 精确校验显示 `.pyc/.pyo/__pycache__`、`.pytest_cache`、`artifacts/`、`.dev_sim_data/`、`.ariadne/`、`.trae/`、`.claude/`、`.codex/`、`build/dist/htmlcov/.tox/.cache/node_modules/venv/.venv` 均 0 命中。
3. **与既有 CI 记录一致**：本次补算的 source/test/review 三个 snapshot_id 与 `ci.json` 中记录的 `c026eb5a…`/`b854989c…`/`d4a77bce…` 完全一致，证明候选源码内容自 CI 通过后未变化。
4. **T8 == T9**：T8 与 T9 受评源码内容一致（仅新增已排除的本地执行产物与 CI 证据），共享范围下三组快照 ID 完全相同；此前 T8（rule-review/attempts/0006）记录的 `9e0e72cd…` 为本地 sha256 口径，本次以共享 dev_sim 范围口径补算为 `c026eb5a…`，与 T9 对齐。
5. **REQ-6 相关性**：排除范围确保快照只覆盖真实业务源码/测试/必要配置，不含工具生成文件；临时测试环境位于 `/tmp`（隔离、离线），支持“不使用真实外部服务”的约束核验。

结论：T8/T9 快照补算与排除范围核验通过。
