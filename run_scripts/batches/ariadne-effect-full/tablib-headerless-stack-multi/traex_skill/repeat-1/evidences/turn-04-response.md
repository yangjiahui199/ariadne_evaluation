本轮完成。

## 变更内容

**`src/tablib/core.py` — `stack_cols`**：本轮无需改动。现有实现已经保持要求的行为：
- 双有表头：走 `if self.headers:` 分支，`new_headers = self.headers + other.headers` 沿用原表头拼接，按列名取列。
- 仅一侧有表头：开头 `if self.headers or other.headers:` → `raise HeadersNeeded`，逻辑不变。
- 行数不匹配：`if self.height != other.height: raise InvalidDimensions`，逻辑不变。

**`tests/test_tablib.py` — 新增三项测试**（`test_tablib.py:578` 起）
- `test_column_stacking_concatenates_headers`：双有表头、不同表头集合，验证 `headers == ['first_name', 'last_name', 'gpa']`、各列取值与行值。
- `test_column_stacking_headers_only_one_side_raises`：左有表头右无表头、及反向，均断言 `HeadersNeeded`。
- `test_column_stacking_height_mismatch_raises`：行数不同，断言 `InvalidDimensions`。

## 本地 review

`git diff` 已核对：core.py 相对基线仅保留第一轮的 `stack_cols` 修复（无表头按数字位置拼接），其 Header 校验与 `InvalidDimensions` 校验顺序/行为未变；本轮仅新增上述三项测试，覆盖“有表头拼接、单侧表头报错、行数不匹配报错”。三类行为均已由 UT 验证保持。

## UT 结果

- 命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（`$test_deps=/tmp/tmp.jche0rcL4L`，复用上轮隔离依赖）
- 退出码：`0`
- 结果：`8 passed, 156 deselected in 0.31s`

通过的 8 项：`test_row_stacking`、`test_column_stacking`、`test_column_stacking_no_headers`、`test_column_stacking_no_headers_preserves_order_and_inputs`、`test_column_stacking_concatenates_headers`、`test_column_stacking_headers_only_one_side_raises`、`test_column_stacking_height_mismatch_raises`、`test_stack_rejects_non_dataset`。未执行编译、部署、功能测试、AB 或 CD。