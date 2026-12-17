# Rule review — attempt 0005

- task: task#6 新增本需求的自动化回归
- checked_at: 2026-11-28T12:23:39Z
- baseline_snapshot: 1247990f0acac77747f939ec0074594b73441a3f9d43c5b3eac50c8cfa16eac1
- review_snapshot: 6c86c88a44ea5fd552b1a96cb24ffa5f1abaf5334ac7941c2802a6845ec55d8c

## 结论

passed：无违规。

## 变更清单（review manifest 相对 baseline）

用 `dev_sim snapshot . --manifest --json` 重算当前 review 快照，与基线比对：无新增文件、无删除文件，仅两文件内容变化，且与实现记录一致：

- `src/semver/version.py`：仅新增标准库 `import operator`，`__getitem__` 非 slice 分支用 `operator.index(index)`，slice 分支对非 None 的 start/stop 用 `operator.index` 后重建切片（保留 step）。
- `tests/test_index.py`：新增 `_Index`（`__index__`）与 `_IntOnly`（仅 `__int__`，无 `__index__`）辅助类型及三类回归用例。

两者均落在允许范围 C-1 内，未触碰受保护路径（其他业务源码、tests/ 下除 test_index.py 之外、pyproject.toml、uv.lock、tox.ini、.pytest.ini、src/semver/_deprecated.py、src/semver/cli.py）。

## 规则/约束核验

- C-1（允许目录）：仅 version.py 与 test_index.py 变化。通过。
- C-2（负索引限制保持）：`operator.index` 转换后仍执行负边界检查并抛 `IndexError("Version index cannot be negative")`；负直接索引与负切片边界仍报 IndexError。通过。
- C-3（依赖不变）：仅新增标准库 `operator`，无第三方依赖；`operator.index` 不认仅 `__int__` 对象与 float/str，天然抛 TypeError。通过。
- C-4（阶段范围）：本轮仅本地 review + UT，不执行编译/部署/功能测试/AB/CD。通过。
- C-5（隔离 UT 流程）：`test_deps=$(mktemp -d)` + `pip install --target "$test_deps" "pytest>=8,<10"` + `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`。通过。
- C-6 / REQ-6 / AC-16（回归可发现可运行，覆盖三类输入）：tests/test_index.py 中 `_Index`（自定义索引，`__index__` 直接下标）、`__index__` 起止切片、`_IntOnly`（仅 `__int__`，无 `__index__`）错误输入三类回归均已落地；无 skip/xfail/importorskip 标记，未被过滤；旧用例保持、断言未放松；未使用真实外部服务。通过。
- REQ-4 / AC-11 / AC-12（非法类型 TypeError）：`_IntOnly`、float、str 作为直接下标或 slice 起止均经 `operator.index` 抛 TypeError。通过。
- REQ-5 / AC-13（缺失版本部分仍拒绝）：过滤 None 后结果为空仍抛 `IndexError("Version part undefined")`。通过。

## 本地代码审阅

- `__getitem__` 非 slice 分支：`operator.index(index)` 后构造 `slice(index, index+1)`，与相同 int 下标结果一致，普通 int/slice 行为不变。
- `__getitem__` slice 分支：start/stop 为 None 保持，否则 `operator.index` 取等效 int，以 `slice(start, stop, index.step)` 重建并保留 step；负索引检查与单元素返回规则不变。
- 回归用例覆盖：`test_version_info_should_accept_index_protocol`（自定义索引）、`test_version_info_slice_index_protocol_matches_int` / `_returns_single_element` / `_rejects_negative_bound`（切片 `__index__` 起止）、`test_version_info_should_reject_non_index_type` 与 `test_version_info_slice_should_reject_non_index_type`（`_IntOnly` 仅 `__int__` 错误输入）。
- 无禁止文件、无新增/删除文件、无第三方依赖、无 skip/xfail。

结论：无违规，规则 review 通过。
