已完成本轮改动并完成 review 与 UT。

## 变更内容
- `src/semver/version.py:635-637`：`Version.__getitem__` 对非 `slice` 下标改用 `operator.index(index)`，接受实现 `__index__` 的对象，并保持原负索引限制（`IndexError: Version index cannot be negative`）。
- `tests/test_index.py`：新增 `IndexValue`（`__index__`）及 5 项等值测试、负索引 `IndexError` 测试、非可索引对象 `TypeError` 测试。
- `changelog.d/pr503.feature.rst`：新增 feature 变更说明。
- `docs/usage/access-parts-through-index.rst`：补充 `__index__` 协议说明与示例。

## 本地 review
`git diff` 已逐项核对：仅改动允许范围内文件；`operator` 导入新增、`cast(slice, ...)` 冗余行移除（`cast` 仍在同方法后续使用）；int/slice 原有行为不变。

## UT 结果
- 隔离依赖准备：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.nEnCRRMvGe`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`139 passed in 0.25s`

本轮结束。