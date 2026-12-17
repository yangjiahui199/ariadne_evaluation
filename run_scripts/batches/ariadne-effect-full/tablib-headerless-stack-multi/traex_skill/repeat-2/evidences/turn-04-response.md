本轮完成。

## 变更内容

本轮仅补充测试，`src/tablib/core.py` 的 `stack_cols` 现有实现已满足本轮要求，无需改动：

- **双有表头**：沿用 `self.headers + other.headers` 拼接表头，并逐列 `append_col`，保持原顺序。
- **仅一侧有表头**：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`，保持不变。
- **行数不匹配**：`if self.height != other.height: raise InvalidDimensions`，保持不变。

**`tests/test_tablib.py`** 新增 3 个测试：

- `test_column_stacking_with_headers`：双有表头且不同宽度，验证表头按序拼接、数据列顺序正确。
- `test_column_stacking_mixed_headers_raises`：左有表头/右无表头、以及反向两种情况均抛 `HeadersNeeded`。
- `test_column_stacking_height_mismatch_raises`：行数不等抛 `InvalidDimensions`。

## 本地 review

- 断言与实现一致：`headers` 属性由 setter 转为 `list`，故表头断言用列表比较（首轮误用元组导致 1 例失败，已修正）。
- 三个新增用例逐一覆盖本轮三条保持性要求，未改动 `stack_cols` 的任何逻辑。

## 测试结果

命令：

```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

结果：

```
8 passed, 156 deselected in 0.28s
```

退出码：`0`