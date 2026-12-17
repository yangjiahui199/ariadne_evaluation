复核完成，未发现缺陷，本轮未制造新功能或改动。

## 逐项 review

**实现 `stack_cols`（`core.py:769`）**
- `not isinstance(other, Dataset)` → `TypeError` ✓
- 仅一侧有表头 → `HeadersNeeded`（先于行数检查）✓
- `height` 不一致 → `InvalidDimensions` ✓
- 双有表头：`new_headers = self.headers + other.headers`，按表头名取列拼接 ✓
- 双无表头：`new_headers = None`，`range(self.width)` / `range(other.width)` 按数字列位置拼接，不遍历 `None` ✓
- 全程只写新建的 `_dset`，左右输入不被就地修改 ✓

**边界一致性**
- 文档声明的三类边界（行数一致、单侧表头报错、混用报错）与实现顺序/异常类型一一对应 ✓

**回归测试（`tests/test_tablib.py`）**
- 8 个测试名均含 `stack`，被 `-k stack` 实际选中：`test_row_stacking`、`test_column_stacking`、`test_column_stacking_no_headers`、`test_column_stacking_no_headers_preserves_order_and_inputs`、`test_column_stacking_concatenates_headers`、`test_column_stacking_headers_only_one_side_raises`、`test_column_stacking_height_mismatch_raises`、`test_stack_rejects_non_dataset`
- 覆盖：双无表头、多列顺序、输入不可变、不兼容输入（TypeError/HeadersNeeded/InvalidDimensions）、有表头拼接 ✓

**说明一致性**
- `stack_cols` 文档串描述双无表头按列索引拼接、混用报错、行数需一致，并附兼容例子；例子输出已实测为 `[('John', 90, 3.5), ('George', 67, 2.5)]`、`headers=None`，与文档注释一致 ✓

**范围**
- `git diff --stat`：仅 `src/tablib/core.py`（`+47/-11`，含 docstring 与实现）和 `tests/test_tablib.py`（`+105`）两文件，均在允许范围内；`.trae/` 为既有未跟踪目录，与本任务无关。依赖与不相关行为未变。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`）
- 退出码：`0`
- 结果：`8 passed, 156 deselected in 0.24s`

未执行编译、部署、功能测试、AB 或 CD。