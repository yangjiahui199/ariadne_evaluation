本轮完成，已 review 并跑完 UT。

## 变更内容
- `src/semver/version.py:635-653`：对切片统一规范化 `start`/`stop`，非 `None` 时经 `operator.index()` 转换（支持 `__index__`），步长 `step` 原样保留；负索引限制检查保留，单元素返回标量规则不变。
- `tests/test_index.py`：新增切片 `__index__` 用例（含缺省起止 `slice(None, IndexValue(3))`、`slice(IndexValue(2), None)`、步长保留 `slice(IndexValue(0), IndexValue(5), 2)`、单元素 `slice(IndexValue(0), IndexValue(1)) -> 1`）及负切片 `IndexError` 用例。
- `changelog.d/pr503.feature.rst`：补充切片 `start`/`stop` 支持 `__index__`、步长不变的说明。
- `docs/usage/access-parts-through-index.rst`：补充切片边界实现 `__index__` 的文档示例。

## 本地 review
`git diff` 逐项核对：仅动允许范围文件；int/slice 原行为兼容（149 通过，含既有 `slice(5,0,-2)`、`slice(3)`、单元素规则等用例）；`operator.index` 对已为 int 的边界仅原样返回，不改变语义。

## UT 结果
- 隔离依赖：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.GLgMORShB9`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`149 passed in 0.18s`

本轮结束。