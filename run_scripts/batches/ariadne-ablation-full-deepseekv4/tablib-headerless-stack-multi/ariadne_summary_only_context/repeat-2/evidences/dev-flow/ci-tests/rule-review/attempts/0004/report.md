# 本地 review 结论（rule_review）— attempt 0004

- node: dev_flow_ablation/ci_test
- 基线: 6da2b461（Benchmark baseline）
- 对照产物: artifacts/dev-flow/requirement-plans/plan.json（约束 C1–C7、需求 R1–R10、验收 AC1–AC11）
- 复查时间: 2026-12-06T16:15:41Z（fresh review，覆盖当前 diff，含“两行三列 + 两行一列”用例）
- 当前快照: source_snapshot=86c1a81bd996f304891c862bd2ae352a4aa04f31364ac109d67289b4be56f200、test_snapshot=58cce44bb1f8d70cb5a6ff294067d260c81524484d95c1c3a757466a404292e3、review_snapshot=d36e39365bd84c2a1947732b4944907d8fdeb2bfcb48e4b16586270cfa2071ec（与 implementations/source.json 一致）

## 1. 变更范围核对

`git diff --name-only` 显示实际变更仅两个文件，均在允许范围内：

- `src/tablib/core.py`：仅 `Dataset.stack_cols` 方法及其 docstring（一个 docstring hunk + 一个方法体 hunk，+31/−12），其余方法零改动。
- `tests/test_tablib.py`：仅追加 7 个与 stack_cols 相关的新测试方法（+114 行、0 删除），0 修改、0 删除既有测试。

受保护路径零改动：`src/tablib/` 除 core.py 外其他文件、`tests/` 除 test_tablib.py 外其他测试、`tests/test_tablib.py` 现有测试函数、`pyproject.toml`、`tox.ini`、`pytest.ini`、`docs/*.rst`、`README.md`、`HISTORY.md`、`.github/**` 均未变化。隔离测试依赖安装到 mktemp 临时目录（/tmp/tmp.IPUH1k3654），未写入仓库任何依赖/配置文件。plan.json 的 todos 无 `ab_validate` / `cd_release` 阶段项。符合 C1–C4、C6、C7、R5、AC6。

## 2. stack_cols 改动核对（src/tablib/core.py:769-819）

- **无表头且等行数按列拼接（R1/R2/R6）**：两侧 `headers` 均为 `None` 时，`if self.headers or other.headers:` 为假，跳过 HeadersNeeded 校验；`self.height != other.height` 仍校验 InvalidDimensions；随后进入 `else` 分支，按 `range(self.width)` / `range(other.width)` 调用 `self.get_col(index)` / `other.get_col(index)` 逐列 `append_col(col=...)`。`_dset` 由 `Dataset()` 构造，初始 `headers` 为 `None`，`insert_col` 中 `if self.headers:` 为假不会写表头，结果保持 `headers is None`。左右 `range` 独立，列数（width）可不同；`get_col` 按索引取原始单元格值，`_clean_col` 仅做 `list()` 浅复制，不做类型强制转换，逐单元格类型保持不变；self 列在前、other 列在后且各自顺序不变。全程不迭代 `self.headers` / `other.headers`，消除原实现 `for column in None` 的 TypeError。✅
- **空无表头数据集（height=0, width=0）**：`range(0)` 不产生迭代，返回空且 `headers is None` 的 Dataset，不抛异常。✅
- **有表头行为不变（R3/AC3）**：两侧均有表头时走 `if self.headers:` 分支，`for column in self.headers` / `other.headers` 与 `_dset.headers = self.headers + other.headers` 与原实现一致。✅
- **异常语义不变（R3/AC4）**：
  - `not isinstance(other, Dataset)` → TypeError（未改动，方法体首行）；
  - 仅一侧有表头 → HeadersNeeded（`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded` 为未改动的上下文行，保留）；
  - `self.height != other.height` → InvalidDimensions（未改动）。✅
- **不就地修改左右输入（R7/AC8）**：`get_col` 返回新 list，`append_col`/`insert_col` 只在新建的 `_dset` 上构造新的 `Row` 对象，不触碰 self/other 的 `_data`、headers、width、height。✅

## 3. 测试改动核对（tests/test_tablib.py）

diff 仅含追加（114 行新增、0 行删除），新增 7 个测试均与 stack_cols 相关：

- `test_column_stacking_no_headers`（无表头等行数拼接：headers is None、height/width、逐行值、按列名访问抛 HeadersNeeded）
- `test_column_stacking_no_headers_empty`（空数据集拼接保持无表头且为空）
- `test_column_stacking_no_headers_rejects_mixed_headers`（单侧表头抛 HeadersNeeded）
- `test_column_stacking_no_headers_rejects_height_mismatch`（行数不等抛 InvalidDimensions）
- `test_column_stacking_no_headers_different_width`（不同宽度拼接：列顺序 + 逐单元格类型 (int,str,float,bool,str)）
- `test_column_stacking_no_headers_two_rows_three_and_one_col`（无表头 2x3 + 2x1 按列拼接：结果仍为两行、width=4、headers is None，左侧三列来自 first 保持原顺序、右侧一列来自 second，逐列 get_col 顺序断言）
- `test_column_stacking_no_headers_does_not_mutate_inputs`（输入 _data/headers/width/height 不变、结果不与输入共享可变行）

既有 `test_column_stacking`、`test_row_stacking`、`test_stack_rejects_non_dataset` 未被修改/删除，符合 C2、R8、AC9。

## 4. 公开说明文档核对（R4/AC5）

公开 API 文档来源为 `stack_cols` 的 docstring（`docs/api.rst` 由 autodoc 引用，无需手改 .rst）。docstring 已准确描述：等行数要求、左右列数可不同、self 列在前 other 列在后且各自列顺序不变、各单元格类型不变、不就地修改左右输入、无表头时按位置拼接且结果无表头、有表头时要求两侧均有表头且结果为 `self.headers + other.headers`、height 不等抛 InvalidDimensions、other 非 Dataset 抛 TypeError。README/HISTORY/docs/*.rst 无改动。✅

## 5. 结论

- rule_review：**passed** — 变更仅限允许范围；stack_cols 无表头等行数拼接（含不同宽度、2x3+2x1）实现正确、结果保持无表头、不遍历空表头、列顺序与逐单元格类型保持、不就地修改输入；有表头行为与三类异常语义不变；docstring 与实现一致；无 AB/CD TODO；受保护路径零改动。
