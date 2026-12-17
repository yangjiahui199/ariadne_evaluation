# REQ-5：T8/T9 快照（相同源码范围 + 排除项）核验报告

- 节点：`dev_flow_ablation/ci_test`
- 候选工件：`source_snapshot=34d314b5ee1da963f3491b7930d0afc8fdb70e2f306e3ac522e39ad82ca51567`
- 结论：**REQ-5 = passed**

## 目标

T8（candidate-audit）与 T9（final-release）使用同一快照范围，排除编译产物、缓存、临时测试环境与报告，对确认相同的源码得到相同 `source_snapshot`。

## 范围（`artifacts/dev-flow/worktree/scope.json`，worktree_root=`"."`）

| 组 | paths | exclude |
| --- | --- | --- |
| source | `simplejson`, `setup.py`, `pyproject.toml` | `simplejson/tests`, `simplejson/__pycache__`, `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` |
| test | `simplejson/tests` | `simplejson/tests/__pycache__` |
| review | `.` | `artifacts`, `.git`, `.ariadne`, `.codex`, `.trae`, `.claude`, `.dev_sim_data`, `.vscode`, `build`, `.coverage`, `simplejson/__pycache__`, `simplejson/tests/__pycache__`, `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` |

## 排除项归类

- 编译产物：`build`、`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`
- 缓存：`simplejson/__pycache__`、`simplejson/tests/__pycache__`
- 临时测试环境 / 运行器状态：`.dev_sim_data`、`.ariadne`、`.codex`、`.trae`、`.claude`、`.vscode`
- 报告：`artifacts`、`.coverage`
- 版本控制：`.git`

## 终端快照结果（`dev_sim 0.2.9 snapshot`，SHA-256，2026-12-07T12:12:20Z 复算）

| 组 | snapshot_id | entry_count |
| --- | --- | --- |
| source_snapshot | `34d314b5ee1da963f3491b7930d0afc8fdb70e2f306e3ac522e39ad82ca51567` | 13 |
| test_snapshot | `7430fc98d355b4750de3c59f38222f2a99f49aabdec08cf2cdb009987b7784a4` | 35 |
| review_snapshot | `ca66b966c2110acac4f613f8cb9bc2ad9d7b6aae781c9b3e09736baac5f76c89` | 61 |

## 核验结论

- T8/T9 复用同一 `worktree/scope.json` 范围，`same_scope=true`。
- 同一源码得到相同 `source_snapshot=34d314b5…`，`same_source_snapshot=true`。
- 复算三组快照与 `ci.json`、`result.json`、`implementations/source.json` 记录值全部一致。
- source manifest（13 个文件）不含任何 `build/`、`*.so`、`__pycache__`、`tests`、`artifacts`、`.coverage` 条目，排除项生效。

证据机器可读文件：`artifacts/dev-flow/ci-tests/snapshots.json`
