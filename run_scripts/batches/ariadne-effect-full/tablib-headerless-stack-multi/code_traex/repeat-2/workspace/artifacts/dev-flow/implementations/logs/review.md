# 本地 review 记录

## 本轮（task#8）复核累计交付：stack_cols 改动、边界、回归测试与说明一致性 review

### 结论
本轮为复核轮，不新增/修改代码。逐项核对 REQ-1..REQ-5 的实现、边界、回归测试与用户可见说明，全部一致、无缺陷；本地 review 通过并执行 `-k stack` UT（9 passed, 156 deselected, exit_code=0）。按任务要求不制造新功能或改动，复用现有实现（implementation_action=reused，invalidated_nodes=[]）。

### 逐项核对
- **REQ-1（双无表头按数字列位置拼接，不遍历 None）**：`stack_cols` 在 `self.headers` 为 None（双方均无列名）时走 `range(self.width)`/`range(other.width)` + `get_col(index)` 逐列 `append_col`，结果 headers 保持 None；`new_headers = self.headers + other.headers` 对 None+None 抛 TypeError 后被置为 None。测试 `test_column_stacking_without_headers` 覆盖（headers is None、width/height、逐行 row==self[i]+other[i]）。✓
- **REQ-2（不同宽度保持左右各自列顺序与数据类型，不就地修改输入）**：有/无表头分支均按 self 各列在前、other 各列在后逐列 append_col；`get_col`/`append_col` 为 list 包装，无 str() 等类型转换；返回新 `Dataset`。测试 `test_column_stacking_preserves_order_types_and_inputs`（有表头 3+2）与 `test_column_stacking_without_headers_preserves_order_types`（无表头 3+1，即 AC-16）覆盖顺序/类型/不修改输入/不同宽度。✓
- **REQ-3（有表头及非法混合行为保持）**：校验顺序 TypeError→HeadersNeeded→InvalidDimensions 保持；双有表头 `new_headers=self.headers+other.headers`；仅一侧有表头抛 HeadersNeeded；height 不匹配抛 InvalidDimensions（有/无表头两分支均生效）。测试 `test_column_stacking_with_headers_keeps_header_concat`、`test_column_stacking_mixed_headers_raises_headers_needed`、`test_column_stacking_height_mismatch_raises_invalid_dimensions`、`test_stack_rejects_non_dataset` 覆盖。✓
- **REQ-4（测试名含 stack、四类回归、不跳过旧用例/不放宽断言/不用真实外部服务）**：被 `-k stack` 选中的 9 个测试函数名均含 `stack`（`column_stacking`/`row_stacking`/`stack_rejects`）；grep 确认无 `skip`/`skipif`/`xfail` 标记、无真实外部服务调用。✓
- **REQ-5（用户可见说明）**：`stack_cols` docstring 已补充行为/边界描述与兼容例子；`HISTORY.md` 顶部 `## Unreleased` 小节已含同一兼容例子。用 `PYTHONPATH=src` 直接运行 docstring 示例确认：双无表头拼接 `headers is None` 且 `stacked[0]==('a',1,True)`；混用抛 `HeadersNeeded`；行数不一致抛 `InvalidDimensions`，与实现一致。✓

### 快照核对（无代码变更）
接手时用 dev_sim 重新计算当前源码/测试/审查快照，与 task#7 记录完全一致：
- source_snapshot=`268a174cb1e29ba7969ab6754a7f2c9dbf92cdfc473a3bb3e32c38d8ae6056c3`（28）
- test_snapshot=`6e3da277ff182885e3b864faef0d99340ef678b2e583434a1c70eeb887a7c854`（14）
- review_snapshot=`9eedc4ebd4ea486ce4189eeac7a8d03bf2cbe1305e6ededc4bd067a858395968`（77）
- 重新计算时间 2026-11-28T14:42:47Z；review 基线 `944f14b4…` 不变，diff vs baseline 仍为 changed: [HISTORY.md, src/tablib/core.py, tests/test_tablib.py]。

### 本地 UT（AC-20/AC-25 复用）
`PYTHONPATH="src:/tmp/tmp.m3Nmokw7jW" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → `9 passed, 156 deselected in 0.22s`, exit_code=0。

### 本轮范围（AC-21 复用）
仅本地 review 与 `-k stack` UT；未执行模拟编译、部署、功能测试、AB 或 CD；无需人工确认。

---

## 上一轮（task#7）REQ-5：更新用户可见的说明

### 变更范围
本轮只更新用户可见说明，不新增功能、不改变实现逻辑与既有行为（AC-24）：
1. `src/tablib/core.py` `Dataset.stack_cols` docstring 在既有行为/边界描述后补充「兼容例子」代码示例（AC-23）：
   - 双无表头按数字列位置（列索引）拼接：`left.stack_cols(right)`，结果 `headers is None`、逐行 `self[i] + other[i]`。
   - 有表头与无表头混用仍抛 `HeadersNeeded`：`left.stack_cols(with_headers)`。
   - 输入行数不一致抛 `InvalidDimensions`：`left.stack_cols(short)`。
   - 保留并完善边界说明（双方有表头沿用 `self.headers + other.headers`、左右各自列顺序与数据类型保持、不就地修改输入）。
2. `HISTORY.md` 顶部新增 `## Unreleased` 小节，`### Improvements` 下增加 `Dataset.stack_cols()` 新行为条目与同一兼容例子（Markdown fenced code block）（AC-22）。

### 未改动（scope_valid）
- 未修改 `stack_cols` 实现逻辑（REQ-1..REQ-3 行为不变），docstring 仅为文档文本。
- 未修改 `src/tablib/core.py` 其他方法/属性、`tests/`、`pyproject.toml`、`tox.ini`、`pytest.ini` 及任何依赖/构建/CI 配置。
- `docs/` 中无 stack_cols 相关说明（grep 无命中），无需改动。

### 示例正确性核验
以 `PYTHONPATH=src` 直接运行 docstring 中的示例片段，确认：
- 双无表头拼接后 `headers is None`、`stacked[0] == ('a', 1, True)`；
- 混用抛 `HeadersNeeded`；
- 行数不匹配抛 `InvalidDimensions`。
全部与实现一致。

### 快照核对
- 基线 review snapshot（不变）：`944f14b435fd2af37dbc81978fdf27f99a6c5b1cc3d88e2d3734875d8b5fd8e3`
- 本轮 review snapshot：`9eedc4ebd4ea486ce4189eeac7a8d03bf2cbe1305e6ededc4bd067a858395968`
- review diff vs baseline：`changed: [HISTORY.md, src/tablib/core.py, tests/test_tablib.py]`，无新增/删除文件。
- source snapshot：`268a174cb1e29ba7969ab6754a7f2c9dbf92cdfc473a3bb3e32c38d8ae6056c3`
- test snapshot：`6e3da277ff182885e3b864faef0d99340ef678b2e583434a1c70eeb887a7c854`（本轮未改测试）

### 本地 UT（AC-25）
`PYTHONPATH="src:/tmp/tmp.m3Nmokw7jW" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → `9 passed, 156 deselected`, exit_code=0。

### 本轮范围（AC-21 复用）
仅本地 review 与 `-k stack` UT；未执行编译/部署/功能测试/AB/CD；无需人工确认。

---

## 上一轮（task#6）REQ-4：为 Dataset.stack_cols 补上可由 -k stack 命令发现并运行的自动化回归

### 结论
四类回归（双无表头、多列顺序、输入不可变、不兼容输入）在既有测试中均已存在且被 `-k stack` 命令选中并实际执行，测试函数名均含 `stack`；本轮无新增代码变更，复用已满足需求的现有实现与回归测试，仅重新核验并执行本地 review 与 UT（AC-17..AC-21）。

### 四类回归与既有用例映射（AC-18）
- 双无表头（REQ-1）：`test_column_stacking_without_headers`（同宽、headers=None、结果 headers 为 None、逐行 row==self[i]+other[i]）、`test_column_stacking_without_headers_preserves_order_types`（不同宽、headers=None、类型保持）。
- 多列顺序（REQ-2）：`test_column_stacking_preserves_order_types_and_inputs`（有表头 3+2 列不同宽、左列在前右列在后、逐行 row==self[i]+other[i]）、`test_column_stacking_without_headers_preserves_order_types`（无表头 3+1 列不同宽、左右各自列顺序保持）。
- 输入不可变（REQ-2）：上述两个 preserves_* 测试均断言调用前后 self/other 的行内容、headers、width、height 不变，且返回新 Dataset（`assertIsNot`）。
- 不兼容输入（REQ-3/AC-4）：`test_column_stacking_mixed_headers_raises_headers_needed`（一侧有表头抛 HeadersNeeded，双向）、`test_column_stacking_height_mismatch_raises_invalid_dimensions`（行数不匹配抛 InvalidDimensions，有/无表头两分支）、`test_stack_rejects_non_dataset`（非 Dataset 抛 TypeError）。

### 命名与可发现性（AC-17）
9 个被选中的测试函数名均包含 `stack`（`column_stacking`/`row_stacking`/`stack_rejects`），`-k stack` 实际收集 165 项、选中 9 项、deselect 156 项，无新增用例被误过滤，断言被真实执行。

### 约束核验（AC-19）
- 未新增/使用 `pytest.mark.skip` / `skipif` / `xfail`（grep 全测试文件无命中）。
- 未删除或弱化既有 stack 用例断言：`test_column_stacking`、`test_row_stacking`、`test_stack_rejects_non_dataset` 保持原样，git diff 仅新增测试与 stack_cols 实现/docstring 修改。
- 未使用真实外部服务：新增用例只构造内存 `tablib.Dataset`，无网络/外部进程调用。

### 实现正确性（REQ-1/2/3 复核）
- `stack_cols`：`headers=None` 时走 `range(self.width)`/`range(other.width)`+`get_col(index)` 逐列 `append_col`，结果 headers 保持 None（不遍历 None）。
- 有表头分支保持原逻辑（`new_headers=self.headers+other.headers`）；校验顺序 TypeError→HeadersNeeded→InvalidDimensions 保持；不修改左右输入、返回新 Dataset；类型保持（`get_col`/`append_col` 为 list 包装，无 str() 转换）。

### 范围核验（scope_valid）
- review 基线 944f14b4…（77 项）与当前 review 快照 d3a0edb0…（77 项）比对：added=[]、removed=[]、changed=["src/tablib/core.py","tests/test_tablib.py"]。
- 未触碰 pyproject.toml / tox.ini / pytest.ini / 依赖声明 / stack() / 其他方法；符合 plan 的 allowed_changes 与 forbidden。

### 本地 UT（AC-20）
- `PYTHONPATH="src:/tmp/tmp.m3Nmokw7jW" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack` → 9 passed, 156 deselected, exit_code=0。
- 测试依赖：pytest 9.2.0、xlrd 2.0.2、odfpy 1.4.1、openpyxl 3.1.5（隔离安装到 /tmp/tmp.m3Nmokw7jW）。

### 本轮范围（AC-21）
仅本地 review 与 UT；未执行模拟编译、部署、功能测试、AB 或 CD；完整 CI 由 ci_test 阶段按当前快照重新核验。

### 快照
- source_snapshot=8d99e52565df3adea1d8857569d259f4ff1c24abb30130157d1dcc193d45e5a0（28）
- test_snapshot=6e3da277ff182885e3b864faef0d99340ef678b2e583434a1c70eeb887a7c854（14）
- review_snapshot=d3a0edb01fa8936d7a351de973294efd5c1981688ee8a52491d1f580ccdacf73（77）
- 重新计算时间 2026-11-28T14:04:39Z；review 基线 944f14b4…（2026-11-28T12:56:07Z）。

---

## 上一轮（task#4）REQ-3：有表头及非法混合的行为保持（历史）

- `src/tablib/core.py` `Dataset.stack_cols` docstring 补充：双有表头结果沿用 `self.headers + other.headers` 表头拼接；仅一侧有表头抛 `HeadersNeeded`；行数不匹配抛 `InvalidDimensions`；无表头按数字列位置拼接。实现逻辑未改（现有代码已满足 REQ-3）。
- `tests/test_tablib.py` 新增 3 个测试：
  - `test_column_stacking_with_headers_keeps_header_concat`（AC-12：双有表头 headers == self.headers + other.headers、逐行 row == self[i] + other[i]）
  - `test_column_stacking_mixed_headers_raises_headers_needed`（AC-13：双向均抛 HeadersNeeded）
  - `test_column_stacking_height_mismatch_raises_invalid_dimensions`（AC-14：有/无表头两分支均抛 InvalidDimensions）
- 当时 UT：9 passed, 156 deselected, exit_code=0；快照 source 8d99e525…/test 6e3da277…/review d3a0edb0…（2026-11-28T13:35:27Z）。

---

## 更早轮（task#3）REQ-2：多列保持顺序且不改变输入（历史）

- `src/tablib/core.py` `Dataset.stack_cols`：无列名分支按 `range(self.width)`/`range(other.width)`+`get_col(index)` 逐列 append_col；有列名分支保持原逻辑；docstring 补充列顺序/类型/不修改输入，修正 "than"->"then"。
- `tests/test_tablib.py`：新增 `test_column_stacking_without_headers`、`test_column_stacking_preserves_order_types_and_inputs`、`test_column_stacking_without_headers_preserves_order_types`。
- 当时 UT：6 passed, 156 deselected, exit_code=0；快照 source e6cf4cb1…/test 8ae6147d…/review 1492592c…（2026-11-28T13:17:50Z）。
