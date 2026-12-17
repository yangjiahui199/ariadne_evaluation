# rule_review — 本地审查报告（attempt 0003）

## 变更范围（允许文件核对）

本轮业务变更仅涉及以下文件，全部落在允许范围（源码 + 测试 + changelog + 索引文档）：

- `src/semver/version.py`（修改）
- `tests/test_index.py`（修改）
- `docs/usage/access-parts-through-index.rst`（修改）
- `changelog.d/503.feature.rst`（新增，`<issue>.<type>.rst` 约定，`feature` 为合法类型）

`tests/test_compare.py` 为 read_only 回归文件，未被修改。其余 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具/CI 产物目录，不属于本次代码变更。未发现越界修改。

## 切片 start/stop 的 operator.index 转换核对

`Version.__getitem__` 当前实现（`src/semver/version.py:645-653`）：

```python
if not isinstance(index, slice):
    index = operator.index(index)
    index = slice(index, index + 1)
else:
    index = slice(
        None if index.start is None else operator.index(index.start),
        None if index.stop is None else operator.index(index.stop),
        index.step,
    )
```

逐项核对：

1. **start/stop 已通过 `operator.index()` 转换以支持 `__index__` 协议对象** — 是。slice 分支对非 `None` 的 `start`、`stop` 分别调用 `operator.index()`，任意实现 `__index__` 的对象都可用作切片边界，等价于其 `__index__()` 返回的整数。
2. **步长保留** — 是。`index.step` 原样透传，不做任何转换或改写；负步长切片（如 `slice(5, 0, -2)`）行为与旧版一致。
3. **缺省起止保留** — 是。`None if index.start is None else ...` 与 `None if index.stop is None else ...` 保证 `start`/`stop` 为 `None`（或缺省，如 `slice(Index(3))` 的 `stop=None`）时保持 `None`，与旧版一致。
4. **单元素返回规则保留** — 是。后续 `part = tuple(filter(...))` 及 `if len(part) == 1: return part[0]` 逻辑未变，切片结果恰好包含一个已定义部分时仍返回标量而非元组（`slice(Index(0), Index(1))` → `1`）。
5. **负值检查保留** — 是。转换后仍为负的 `start`/`stop` 在既有分支抛 `IndexError("Version index cannot be negative")`。
6. **无 `__index__` 协议对象抛 `TypeError`** — 是。非 slice 且无 `__index__` 的对象（如字符串、仅实现 `__int__` 的对象）由 `operator.index()` 提前抛 `TypeError`，与文档一致。

单下标（非 slice）路径使用 `operator.index(index)` 后构造 `slice(index, index + 1)`，与直接整数下标等价；类型标注加入 `typing.SupportsIndex`（项目 `requires-python = ">=3.10"`，`typing.SupportsIndex` 可用）。`int` 本身实现 `__index__`，保留 `int` 标注不影响语义。

## 测试与文档一致性

- `tests/test_index.py` 新增 `Index`（实现 `__index__`）与 `IntOnly`（仅实现 `__int__`）类，覆盖：单下标与整数等价、切片 start/stop 与整数等价、带步长、缺省起止（`slice(None, Index(5), 2)`、`slice(Index(3))`）、单元素返回、负值/越界错误路径，以及无索引协议对象（字符串、float、`IntOnly`）抛 `TypeError`。用例与实现语义一致。
- `docs/usage/access-parts-through-index.rst` 新增单下标与切片边界 `__index__` 支持说明与示例，并说明仅实现 `__int__` 或非索引类型抛 `TypeError`，与实现一致。
- `changelog.d/503.feature.rst` 以面向用户措辞描述该行为，符合 changelog 约定。

## 结论

切片 `start`/`stop` 已通过 `operator.index()` 转换以支持 `__index__` 协议对象，同时保留既有步长、缺省起止（`start`/`stop` 为 `None` 或缺省）与单元素返回规则；变更范围限于允许文件，未越界。rule_review 通过。
