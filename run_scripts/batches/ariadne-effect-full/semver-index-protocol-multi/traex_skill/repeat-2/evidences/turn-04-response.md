本轮变更已完成并 review。核心逻辑在前两轮已使用 `operator.index` 实现，本轮主要是将这些边界“明确化”：补充文档说明并新增针对性测试锁定行为，无代码逻辑改动。

## 变更内容

**`src/semver/version.py`**
- 仅更新 `__getitem__` 的 docstring `:raises` 说明：
  - `IndexError`：负索引、越界或缺失部分。
  - `TypeError`：下标（或切片起止点）未实现 `__index__`，例如只有 `__int__` 的对象。

**`tests/test_index.py`**
- 新增 `IntOnlyProxy`（仅实现 `__int__`，无 `__index__`）。
- 非索引类型（`IntOnlyProxy`、`float`、`-1.0`、`str`、`None`、`object()`）作为直接下标 → `TypeError`。
- 非索引类型作为切片起止点 → `TypeError`。
- 区分边界：`-1`（int）→ `IndexError`，`-1.0`（float）→ `TypeError`。
- 索引协议路径下缺失版本部分（`IndexProxy(3)`、`slice(IndexProxy(3), IndexProxy(4))` 等）→ `IndexError: Version part undefined`。

## Review 结论
- 只有 `__int__` 的对象与其他非索引类型：`operator.index` 只接受 `__index__`，因此均抛 `TypeError`，未被误当作 `int()` 转换。✓
- 负直接索引 / 负切片边界：仍抛 `IndexError: Version index cannot be negative`（既有逻辑 + 新增用例覆盖）。✓
- 缺失版本部分：仍抛 `IndexError: Version part undefined`。✓
- 无依赖或无关行为改动。

## 测试执行（UT）
- 命令：
  ```
  PYTHONPATH="src:/tmp/tmp.JvEVvMKDTC" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
  ```
- 退出码：`0`
- 结果：`165 passed in 0.20s`

未执行编译、部署、功能测试、AB 或 CD，符合本轮范围约束。