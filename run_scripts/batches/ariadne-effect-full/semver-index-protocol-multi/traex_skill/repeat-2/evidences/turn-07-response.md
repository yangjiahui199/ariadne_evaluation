本轮已完成用户可见说明更新并 review。

## 变更内容（`src/semver/version.py`）

仅更新 `Version.__getitem__` 的 docstring，补充新行为的兼容示例，未改动任何功能逻辑：

- 示例展示 `__index__` 对象与普通整数等价：`ver[Index()] == ver[1]` → `True`。
- 示例展示切片边界同样支持 `__index__`：`ver[slice(Index(), 3)]` → `(4, 5)`。
- 示例展示负位置仍拒绝：`ver[-1]` → `IndexError: Version index cannot be negative`。
- `:param`/`:raises` 已在此前轮次完善，本轮保持，整体说明覆盖新行为、边界与异常语义。

（`docs/usage/access-parts-through-index.rst` 已在早前轮次补充过同类示例，本轮无需重复改动。）

## Review 结论
- docstring 示例已逐一用真实 `Version` 运行验证，输出与预期一致（`3 4 5` / `True` / `(4, 5)` / `IndexError: Version index cannot be negative`）。
- 仅说明性改动，无依赖、逻辑或无关行为变化。

## 测试执行（UT）
- 命令：
  ```
  PYTHONPATH="src:/tmp/tmp.zMn4LWkpVf" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
  ```
- 退出码：`0`
- 结果：`166 passed in 0.22s`

未执行编译、部署、功能测试、AB 或 CD，符合本轮范围约束。