本轮完成，已 review 并跑完 UT。

## 变更内容
- `src/semver/version.py`：仅更新 `__getitem__` 文档字符串，明确 `:raises IndexError:`（越界/缺失部分/负位置边界）与 `:raises TypeError:`（非整数、非切片、未实现 `__index__` 的对象）。运行时行为无需改动——`operator.index()` 已保证 `__int__`-only 对象与其他非索引类型抛 TypeError，负边界抛 IndexError，缺失部分抛 IndexError。
- `tests/test_index.py`：新增 `IntOnlyValue`（仅 `__int__`）及用例：
  - 非索引类型直接下标（`IntOnlyValue`、float、str、None）→ TypeError；
  - 非索引类型切片边界（`__int__`-only、float、str 作 start/stop）→ TypeError；
  - `__index__` 直接下标/切片访问缺失部分 → `IndexError: Version part undefined`。
- `changelog.d/pr503.feature.rst`：补充 `__int__`-only/无整型转换继续 TypeError、负边界继续 IndexError 的说明。
- `docs/usage/access-parts-through-index.rst`：补充“仅 `__index__` 被接受，仅 `__int__` 或无整型转换抛 TypeError”说明。

## 本地 review
`git diff` 已逐项核对：仅动允许范围文件；负索引检查与缺失部分拒绝逻辑未变；`operator.index` 语义已先行用 python 片段验证（`__int__`-only/float/str/None → TypeError，负位置 → IndexError，缺失 → IndexError）。

## UT 结果
- 隔离依赖：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.1rYfJUIBdp`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`163 passed in 0.22s`

本轮结束。