本轮变更已完成并 review。

## 变更内容

**`src/semver/version.py`**
- `Version.__getitem__` 在 `index` 为切片时，将其 `start`/`stop` 通过 `operator.index` 归一化为 `int`（`None` 保持原样，即缺省起止不变），并原样保留 `index.step`（不做转换、不修改），保证负步长等既有语义不变。
- 非切片下标仍按上一轮逻辑走 `operator.index` → `slice(i, i+1)`。
- 归一化后再做负索引检查，因此切片起止点经 `__index__` 产生的负数仍抛出 `IndexError: Version index cannot be negative`。

**`tests/test_index.py`**
- 新增切片用例：`__index__` 起点/终点等价性（含 `slice(3)` 缺省起点、`slice(None, 4)`、`slice(1, None)` 缺省终点）、正/负步长保留、单元素解包、负索引拒绝。

**`docs/usage/access-parts-through-index.rst`**
- 统一示例类 `Index`（接受值），补充“下标或切片起止点均可实现 `__index__`，步长保持原样”的说明与 doctest 示例。

## Review 结论
- 满足「切片起点/终点可实现 `__index__`」：`start`/`stop` 被归一化。
- 「保留原切片步长」：`step` 未归一化、未改动，负步长仍返回预期结果。
- 「有缺省起止」：`None` 起止被保留，测试覆盖 `slice(proxy)` 与 `slice(1, None)`。
- 「单元素返回规则」：`slice(3,4)` 仍解包为单值，测试显式断言非 tuple。

## 测试执行（UT）
- 命令：
  ```
  PYTHONPATH="src:/tmp/tmp.cZnKEC0kTd" python3 -m pytest -o addopts= -q tests/test_index.py tests/test_compare.py
  ```
- 退出码：`0`
- 结果：`151 passed in 0.18s`

未执行编译、部署、功能测试、AB 或 CD，符合本轮范围约束。