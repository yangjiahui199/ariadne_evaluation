# T8/T9 快照核验（相同源码范围 + 排除项）

- 产物定位：`artifacts/dev-flow/ci-tests/snapshots.json`（机器可读结果）
- 原始命令输出：`artifacts/dev-flow/ci-tests/snapshots/snapshot_recompute.log`
- 重新计算时间（UTC）：`2026-12-07T13:13:18Z`
- CLI：`dev_sim 0.2.9`，算法 `sha256`，`snapshot_supported=true`
- 范围来源：`artifacts/dev-flow/worktree/scope.json`（`worktree_root="."`，T8/T9 复用同一份范围）

## 1. 计算命令与结果（本次实际重新执行）

三组快照均使用 `dev_sim snapshot --project-root <业务根> --json` 只读计算，不依赖 Git、不提交、不写扫描范围。三组命令退出码均为 0，返回的 `snapshot_id` 与 `entry_count` 与既有记录完全一致。

| 组 | paths | exclude | snapshot_id | entry_count |
| --- | --- | --- | --- | --- |
| source | `simplejson`, `setup.py`, `pyproject.toml` | `simplejson/tests`, `simplejson/__pycache__`, `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` | `8d1fc036c7f40f1960a15f2df2c43883b57119876c620bc60b06a7f55e098df3` | 13 |
| test | `simplejson/tests` | `simplejson/tests/__pycache__` | `f73136801088e059d3a0e21c6009ac38322ff7f07edcbf23ac43698b5510ab4b` | 35 |
| review | `.` | `build`, `artifacts`, `.ariadne`, `.dev_sim_data`, `.claude`, `.codex`, `.trae`, `simplejson/__pycache__`, `simplejson/tests/__pycache__`, `simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` | `38e41543bd059a4763bee55752ee4892ebe4d6acd0fc073e111b85e623426368` | 62 |

## 2. 覆盖范围说明（含明确排除项）

- **source**：业务源码与构建输入，13 个文件 —— `simplejson/`（`__init__.py`、`_speedups.c`、`_speedups_scan.h`、`compat.py`、`decoder.py`、`encoder.py`、`errors.py`、`ordered_dict.py`、`raw_json.py`、`scanner.py`、`tool.py`）、`setup.py`、`pyproject.toml`。测试代码（`simplejson/tests`）归入 test 组，不计入 source；`.so` 编译产物已显式排除。
- **test**：UT 与测试代码，35 个文件 —— `simplejson/tests/` 下全部测试文件（含 `test_decimal.py`、`test_float.py`、`_helpers.py`、`_cibw_runner.py` 等）。
- **review**：业务根 `.` 的累计违规可发现范围，62 个文件 —— 经 `--manifest` 逐文件核对，与 `git ls-files` 的 62 个受控文件一一对应（`.github/workflows/*`、`.vscode/settings.json`、`.gitignore`、`AGENTS.md`、`CHANGES.txt`、`LICENSE.txt`、`MANIFEST.in`、`README.rst`、`conf.py`、`index.rst`、`scripts/*`、`setup.py`、`pyproject.toml`、`tsan_stress_simplejson.py` 及全部 `simplejson/**` 源与测试）。review 的 62 项 manifest 不含任何 `build/`、`*.so`、`artifacts/`、`.ariadne/`、`.dev_sim_data/`、`.claude/`、`.codex/`、`.trae/` 或 `__pycache__` 条目。

### 排除项映射（任务要求 → 实际排除）

| 排除类别 | 排除路径/模式 | 生效组 |
| --- | --- | --- |
| 编译产物 | `build/`、`*.so`（`simplejson/_speedups.cpython-311-x86_64-linux-gnu.so` 及 `build/lib.linux-x86_64-cpython-311/simplejson/_speedups.cpython-311-x86_64-linux-gnu.so`） | review（build 与 .so）、source（.so） |
| 缓存 | `__pycache__`、`*.pyc` | source / test / review |
| 临时测试环境/工具 | `.ariadne`、`.dev_sim_data`、`.claude`、`.codex`、`.trae` | review |
| 报告 | `artifacts/`（含全部 dev-flow 报告与证据） | review |
| 版本库内部 | `.git`（`dev_sim snapshot` 自动跳过） | review |

排除项已明确落盘于 `scope.json`，且三组 `snapshot_id` 与 `artifacts/dev-flow/ci-tests/ci.json` 记录值完全一致（source=`8d1fc036…`、test=`f7313680…`、review=`38e41543…`），证明计算范围未漂移、未纳入任何编译产物/缓存/临时环境/报告。

## 3. T8/T9 一致性

- T8（`candidate-audit`）与 T9（`final-release`）使用同一 `worktree/scope.json` 范围，`same_scope=true`。
- 两交付的 source/test/review 快照 ID 完全相同：
  - `source_snapshot` = `8d1fc036c7f40f1960a15f2df2c43883b57119876c620bc60b06a7f55e098df3`
  - `test_snapshot` = `f73136801088e059d3a0e21c6009ac38322ff7f07edcbf23ac43698b5510ab4b`
  - `review_snapshot` = `38e41543bd059a4763bee55752ee4892ebe4d6acd0fc073e111b85e623426368`

## 4. 结论

T8/T9 快照在同一源码范围内复算完成，排除项（编译产物、缓存、临时测试环境、报告）明确且与既有记录一致，满足 CI 级 must 证据要求。
