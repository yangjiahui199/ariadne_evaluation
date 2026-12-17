# 改动范围核验（scope_valid）

- 比对方式：`dev_sim snapshot . --project-root . --exclude artifacts --exclude .dev_sim_data --exclude .git --exclude .pytest_cache --exclude .coverage --exclude tests/__pycache__ --exclude src/semver/__pycache__ --manifest --json` 的 review manifest，与改动前基线 `artifacts/dev-flow/worktree/baseline.json` 逐文件比对。
- 基线：snapshot_id `d447b0e0f5694db72ee945133dc96d0f8204a414a7b652c19e420953e2a0438e`，entry_count 196。
- 改动后：review_snapshot `83c5f788cf7603bc7b442d368470ef0a792d3988130a32b8ade3535134df98ea`，entry_count 197。

## 范围排除说明

review 范围在既有 `artifacts`、`.dev_sim_data`、`.git` 之外，新增排除运行期生成物 `.pytest_cache`、`.coverage`、`tests/__pycache__`、`src/semver/__pycache__`（由本地 pytest/import 运行产生，属于已确认的生成物，非业务代码）。其中 `.coverage` 为后续 ci_test 覆盖率运行生成，已同步加入排除。该排除已写入 `artifacts/dev-flow/worktree/scope.json`；基线 `baseline.json` 生成时这些目录/文件尚不存在，因此比对不受影响。

## 比对结果

- added：`changelog.d/503.bugfix.rst`
- removed：（无）
- changed：`src/semver/version.py`、`tests/test_index.py`

以上文件均属于允许修改范围（C-1 生产实现仅 version.py、C-2 测试仅 test_index.py、C-3 changelog 仅 changelog.d 新增 bugfix newsfragment）。

## 受保护文件核验

`pyproject.toml`、`uv.lock`、`setup.cfg`、`tox.ini`、`.pytest.ini`、`MANIFEST.in`、`src/semver/` 其他文件、`tests/` 其他文件均未出现在 added/removed/changed 中，未被修改。

结论：范围合规。
