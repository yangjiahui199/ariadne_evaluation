本轮完成，仅更新用户可见说明，未新增功能。

## 变更内容
- `src/semver/version.py` 的 `Version.__getitem__` docstring（`:618-659`）新增兼容示例：
  - `__index__` 与普通整数等价：`ver[IndexValue(0)] == ver[0]`；
  - 切片边界支持 `__index__`：`ver[slice(IndexValue(0), IndexValue(3))]`；
  - 负位置仍拒绝：`ver[-1]` → `IndexError: Version index cannot be negative`。
- 行为代码、`tests/test_index.py`、`changelog.d/pr503.feature.rst` 本轮均未改动。

## 本地 review
`git diff` 复核：本轮仅 docstring 变化；示例已用独立 python 片段逐条验证输出一致（`(3,4,5)`、`True`、切片结果、`IndexError` 消息），未引入新功能或行为变更。

## UT 结果
- 隔离依赖：`python3 -m pip install --target "$test_deps" "pytest>=8,<10"`（`test_deps=/tmp/tmp.vx9V6wA6T8`）
- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py`
- 退出码：`0`
- 结果：`163 passed in 0.23s`

本轮结束。