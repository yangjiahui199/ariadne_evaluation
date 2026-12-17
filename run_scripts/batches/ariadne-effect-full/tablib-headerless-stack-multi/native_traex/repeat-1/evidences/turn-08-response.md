本轮为复核，未做任何改动（未发现缺陷）。

## 本地 review（逐项核对）

**代码 `src/tablib/core.py::stack_cols`**
- 非 `Dataset` 输入 → `TypeError` ✓
- 仅一侧有表头 → `HeadersNeeded` ✓
- 行数不一致 → `InvalidDimensions`（在表头分支之前，对无/有表头均适用）✓
- 双有表头 → `new_headers = self.headers + other.headers`，按各自 `headers` 顺序逐列追加，沿用原表头拼接 ✓
- 双无表头 → `range(self.width)` / `range(other.width)` + `get_col(index)` 按数字列位置拼接，结果 `headers is None`，不遍历 `None` ✓
- 输入不可变 → `get_col`/`self[column]` 生成新列表，`append_col`→`insert_col`→`_clean_col` 仅做 `list()` 拷贝，不写回 `self`/`other` ✓

**公开说明 `src/tablib/core.py` docstring**
- 双无表头按列索引拼接、结果无表头 ✓
- 混用报 `HeadersNeeded` ✓
- 行数需一致否则报 `InvalidDimensions` ✓
- 源数据不被修改 ✓
- 附带无表头拼接兼容示例 ✓
- 与代码实现一致，无矛盾 ✓

**回归测试 `tests/test_tablib.py`（`-k stack` 选中 9 条）**
- 双无表头：`test_column_stacking_without_headers`、`test_column_stacking_three_and_one_columns`、`test_column_stacking_different_widths_without_headers` ✓
- 多列顺序（含 2×3 + 2×1 验收场景）：`test_column_stacking_three_and_one_columns` 等 ✓
- 输入不可变：各不同宽度用例中的 `left.dict`/`right.dict` 前后一致断言 ✓
- 不兼容输入：`test_stack_rejects_non_dataset`（TypeError）、`test_column_stacking_rejects_mixed_headers`（HeadersNeeded，双向）、`test_column_stacking_rejects_height_mismatch`（InvalidDimensions，无/有表头）✓

代码、边界、回归测试与说明四者一致，**未发现缺陷**。本轮未新增功能或改动（`git status` 仅显示前几轮已累计的 `core.py`、`test_tablib.py` 修改与环境中预存在的 `.trae/`）。

## UT 执行

命令：
```
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
其中 `test_deps` 为本轮新建的隔离依赖目录（已安装 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl`）。

退出码：`0`

结果：
```
9 passed, 156 deselected in 0.23s
```

本轮未执行模拟编译、部署、功能测试、AB 或 CD。