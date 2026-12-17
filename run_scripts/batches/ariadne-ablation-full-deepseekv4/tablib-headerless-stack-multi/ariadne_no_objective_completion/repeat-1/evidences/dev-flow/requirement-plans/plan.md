# 需求与执行计划：修复 stack_cols 无表头并排拼接（保持列顺序、数据类型、输入不可变，保留既有行为），并补充 stack_cols 的用户可见说明

- plan_id: `requirement-plan-stack-cols-headerless`
- project_root: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/tablib-headerless-stack-multi/ariadne_no_objective_completion/repeat-1/workspace`
- plan_action: `updated`（在原计划上新增用户可见说明要求 REQ-7 并扩展允许路径到 HISTORY.md，保留既有需求与稳定 ID）
- 状态：需求分析与计划门禁阶段，尚未进入实现与测试。

## 目标

修复 `src/tablib/core.py` 中 `Dataset.stack_cols`：两个无表头（`headers is None`）且 `height` 相等
的 `Dataset` 应按数字列位置并排拼接，返回仍无表头的新 `Dataset`，且实现中不得遍历 `None` 表头。
进一步要求：左右两侧宽度（列数）可以不同，结果保持左列在前、右列在后的各自列顺序；每列元素保持
原始 Python 数据类型；返回新 `Dataset`，不就地修改左右输入。

同时保留并强化三项行为保持约束：

1. 双有表头时沿用原有表头拼接行为（按列名取列追加，新 headers 为 `self.headers + other.headers`）；
2. 只有一侧有表头时继续抛 `HeadersNeeded`；
3. 行数不匹配时继续抛 `InvalidDimensions`。
4. 所有新增测试名必须包含 `stack`，确保被 `-k stack` 实际发现并运行；不跳过旧用例、不放松断言、不使用真实外部服务。
5. 在 `src/tablib/core.py` 的 `stack_cols` docstring 或 `HISTORY.md` 补充 `Dataset.stack_cols` 的用户可见说明：
   覆盖双无表头按数字列索引并排拼接、仅一侧有表头报 `HeadersNeeded`、行数不一致报 `InvalidDimensions`，
   并给出兼容例子；只更新说明、不新增功能，保持既有行为（双有表头沿用原表头拼接、多列顺序与数据类型保持、输入不可变）不变。

## 现状与缺陷定位

- `prepare` 前置已通过：`artifacts/dev-flow/prepare/installation.json` 中 CLI 与三处 skill 均为
  `installed=true`，`cli.snapshot_supported=true`。
- 基线 `src/tablib/core.py` 的 `stack_cols` 在有表头与无表头两条路径上共用
  `for column in self.headers:` / `for column in other.headers:` 取列。当两侧 `headers` 均为 `None` 时，
  对 `None` 迭代会抛 `TypeError: 'NoneType' object is not iterable`，且行为违背“按数字列位置拼接”。
- 无表头修复方向：构造新 `_dset`，对 `range(self.width)` 与 `range(other.width)` 分别用 `get_col(i)`
  取列并经 `append_col` 追加，`new_headers=None`；`get_col` 返回原始单元格值、`append_col → insert_col →
  _clean_col` 仅 `list(col)` 复制、不强制转换，因此保持数据类型；支持左右宽度不同并保持列顺序；
  构造新 Dataset 而不改写 `self`/`other`，满足输入不可变。
- 有表头分支与既有边界（HeadersNeeded / InvalidDimensions / TypeError）保持不变。

## 需求

| ID | 标题 | 说明 |
| --- | --- | --- |
| REQ-1 | 无表头按数字列位置并排拼接，保持列顺序与数据类型 | 两侧均无表头且 height 相等时返回 headers 为 None 的新 Dataset，逐行按列位置拼接（左列前右列后），宽度可不同、保持各自列顺序与元素类型，不遍历 None |
| REQ-2 | 保留双有表头沿用原有表头拼接行为 | 两侧均有表头时沿用原有按列名取列追加，新 headers 为 self.headers + other.headers，不得改变 |
| REQ-3 | 保留边界保护（HeadersNeeded / InvalidDimensions / TypeError） | 只有一侧有表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions、非 Dataset 抛 TypeError |
| REQ-4 | 范围与不相关行为约束 | 仅改 stack_cols 及其 docstring、HISTORY.md 中 stack_cols 相关说明与 tests/test_tablib.py 相关测试，依赖与不相关行为不变，不调度 AB/CD |
| REQ-5 | 输入不可变 | 返回新 Dataset，不就地修改 self/other，headers 与数据保持原值 |
| REQ-6 | 新增测试可发现性与回归质量约束 | 所有新增测试名含 stack 以便 -k stack 选中；不跳过旧用例、不放松断言、不使用真实外部服务 |
| REQ-7 | 补充 stack_cols 用户可见说明（新行为、边界与兼容例子） | 在 docstring 或 HISTORY.md 覆盖双无表头按数字列索引并排、仅一侧有表头报 HeadersNeeded、行数不一致报 InvalidDimensions 并给兼容例子；只改说明、不新增功能、保持既有行为不变 |

## 验收标准

| ID | 验收点 | 覆盖需求 |
| --- | --- | --- |
| ACC-1 | 无表头两侧 height 相等 → 结果 headers 为 None，逐行按数字列位置并排拼接（左列前右列后） | REQ-1 |
| ACC-2 | 无表头时 stack_cols 不遍历 None、不抛 TypeError | REQ-1 |
| ACC-3 | 双有表头沿用原表头拼接：按列名取列，结果 headers = self.headers + other.headers，逐行左列前右列后 | REQ-2 |
| ACC-4 | 边界保护：只有一侧有表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions、非 Dataset 抛 TypeError | REQ-3 |
| ACC-5 | 返回新 Dataset，输入 self/other 的 headers 与数据保持不变 | REQ-5 |
| ACC-6 | 隔离依赖下 pytest -k stack 全部通过且退出码 0 | REQ-1..5 |
| ACC-7 | 不同宽度：结果宽度=两侧之和，左列前右列后，各自列顺序保持不变 | REQ-1 |
| ACC-8 | 数据类型保持：各列元素保持原始 Python 类型（int/str/bool/None 等） | REQ-1 |
| ACC-9 | 所有新增测试名均含 stack，可被 -k stack 实际发现并运行 | REQ-6 |
| ACC-10 | 不跳过旧用例、不放松断言、不使用真实外部服务 | REQ-6 |
| ACC-11 | 用户可见说明（docstring 或 HISTORY.md）覆盖新行为与边界（双无表头按数字列索引并排、仅一侧有表头报 HeadersNeeded、行数不一致报 InvalidDimensions）并给出兼容例子 | REQ-7 |
| ACC-12 | 仅更新相关说明、不新增其他功能；既有行为不变（双有表头沿用原表头拼接、多列顺序与数据类型保持、输入不可变），改动仍限定在允许路径内 | REQ-7/2/4/5 |

测试口径（隔离依赖）：

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

## 实现 TODO

| ID | 类型 | 说明 | 依赖 | 覆盖 |
| --- | --- | --- | --- | --- |
| TODO-1 | implementation | 无表头分支构造新 `_dset`，对两侧 `range(width)` 用 `get_col(i)` 取列并经 `append_col` 追加，`new_headers=None`，不遍历 None，支持不同宽度并保持列顺序与类型，不修改输入 | - | REQ-1/5, ACC-1/2/5/7/8 |
| TODO-2 | documentation | 在 stack_cols docstring 或 HISTORY.md 补充用户可见说明：双无表头按数字列索引并排（不同宽度、列顺序、类型）、仅一侧有表头报 HeadersNeeded、行数不一致报 InvalidDimensions，并给出兼容例子；只改说明、不新增功能、不改变既有行为 | TODO-1 | REQ-1/4/5/7, ACC-1/5/7/8/11/12 |
| TODO-3 | test | 新增 test_column_stacking_headerless（含 stack）：不同宽度、混合类型，断言无表头、逐行并排、宽度列顺序、类型一致、输入未变、不抛 TypeError | TODO-1 | REQ-1/5/6, ACC-1/2/5/7/8/9/10 |
| TODO-4 | test | 新增边界回归：test_stack_cols_rejects_mixed_headers（仅一侧有表头抛 HeadersNeeded）、test_stack_cols_rejects_height_mismatch（行数不匹配抛 InvalidDimensions）；非 Dataset 抛 TypeError 由既有 test_stack_rejects_non_dataset 覆盖（不跳过） | TODO-1 | REQ-3/6, ACC-4/9/10 |
| TODO-5 | test | 新增/补充双表头回归断言：结果 headers == self.headers + other.headers 且按列名取列数据一致（新增 test_column_stacking_preserves_headers 或扩展 test_column_stacking，用例名含 stack） | - | REQ-2/6, ACC-3/9/10 |

## 依赖与约束

- 运行时不新增依赖；测试依赖 `pytest>=8,<10`、`xlrd`、`odfpy`、`openpyxl` 仅用于隔离测试环境。
- 允许改动：`src/tablib/core.py`、`tests/test_tablib.py`、`HISTORY.md`（仅 stack_cols 相关说明）。
- 保持不动：项目依赖、`src/tablib/core.py` 中除 stack_cols 及其 docstring 外的其余代码、`HISTORY.md` 中与 stack_cols 无关的历史条目、不相关行为。
- 不生成 CD/AB TODO（用户未要求发布/实验）。
