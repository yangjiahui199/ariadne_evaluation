# rule_review — 本地审查报告

## 变更范围（允许文件核对）

仅以下文件发生业务变更，全部落在允许范围（源码 + 测试 + changelog + 索引文档）：

- `src/semver/version.py`（修改）
- `tests/test_index.py`（修改）
- `docs/usage/access-parts-through-index.rst`（修改）
- `changelog.d/503.feature.rst`（新增，符合 `changelog.d` 的 `<ISSUE>.<TYPE>.rst` 约定，`feature` 为合法类型）

其余 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为工具/CI 产物目录，不属于本次代码变更。未发现越界修改。

## 实现是否符合标准索引协议

`Version.__getitem__` 变更核心：

```python
if not isinstance(index, slice):
    index = operator.index(index)
    index = slice(index, index + 1)
```

- `operator.index(obj)` 是 CPython 标准索引协议入口，等价于 `type(obj).__index__(obj)`，并强制返回值为整数（非整则抛 `TypeError`）。这与 `list`/`tuple` 等内置容器下标处理路径一致，是标准做法。
- 直接整数下标行为保持不变：`operator.index(0)` 返回 `0`，仍构造 `slice(0, 1)`。
- 负整数仍走 `slice(-1, 0)` 后在既有分支抛 `IndexError("Version index cannot be negative")`，行为不变。
- `slice` 对象分支被显式跳过（`not isinstance(index, slice)`），切片行为不变。
- 无 `__index__` 的对象（如字符串 `"0"`）现在由 `operator.index` 提前抛 `TypeError`，与旧实现最终 `tuple[...]` 抛 `TypeError` 结果一致。
- 类型标注加入 `typing.SupportsIndex`（Python 3.8+，项目最低支持 3.10），`int` 保留用于文档清晰性。

## 测试与文档一致性

- `tests/test_index.py` 新增 `Index` 类实现 `__index__`，覆盖：与整数等价、越界/负索引错误路径、无索引协议对象抛 `TypeError`。用例与实现语义一致。
- `docs/usage/access-parts-through-index.rst` 新增 `__index__` 用法说明，示例与实现一致。
- `changelog.d/503.feature.rst` 用面向用户的措辞描述新能力，使用双反引号包裹符号，符合 changelog 约定。

## 结论

实现符合标准索引协议，未越界修改，变更范围限于允许文件。rule_review 通过。
