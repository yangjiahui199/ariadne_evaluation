# 需求与执行计划：stack_cols 公开说明更新（明确三点行为与边界并提供兼容示例，仅文档、不改实现）

- plan_id: dev-flow-requirement-plan-0001
- 业务根目录：`src`
- 结论：修改原计划（将工作范围重新收敛为“仅更新 stack_cols 用户可见说明 + 本地 review 与指定 UT”，并追加三点行为、兼容示例、保存命令/退出码/结果等验收与 TODO）

## 目标

仅更新 `tablib.core.Dataset.stack_cols` 的用户可见说明（优先 `src/tablib/core.py` 的 `stack_cols` docstring，
或 `HISTORY.md`），明确三点行为与边界：

1. **两个输入均为无表头数据时按列索引拼接**：结果仍为无表头，按列位置（列索引）从左到右拼接；
2. **有表头与无表头数据混用时仍然报错**：抛 `HeadersNeeded`；
3. **输入行数必须一致**：`height` 不等时抛 `InvalidDimensions`（另可注明 `other` 非 `Dataset` 抛 `TypeError`）。

并提供能体现上述行为的**兼容示例**（可复制运行的 Python 代码示例）。

验收范围纳入**本地 review** 与执行命令
`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`，
并**保存命令、退出码与结果**（退出码须为 0）。

约束为**仅更新说明文档**，不新增功能、不改变实现行为、不修改测试；且仅 review 与 UT，
不执行编译/部署/功能测试/AB/CD；用户未要求 AB/CD，不生成 AB/CD TODO。

## 允许改动范围

- `src/tablib/core.py`：仅 `stack_cols` 方法的 docstring（公开说明，不改实现逻辑）。
- `HISTORY.md`：仅当 docstring 不足以承载三点行为与兼容示例时，仅与 `stack_cols` 相关的说明。

禁止改动：`stack_cols` 的实现逻辑、`src/tablib` 下除 `stack_cols` docstring 之外的代码、
`tests/test_tablib.py` 及其它测试文件、`docs/**` 等其它公开文档。

## 行为与测试基线（已实现，本次不得改变）

| ID | 需求 |
| --- | --- |
| REQ-1 | 无表头且 height 相等的两个 Dataset 调用 `stack_cols` 成功不报错。 |
| REQ-2 | 无表头拼接结果仍为无表头（`headers` 为 `None`）。 |
| REQ-3 | 无表头分支按列索引拼接，不得对 `None` 表头迭代或相加。 |
| REQ-4 | 结果符合无表头语义：`headers` 为 `None`、字符串键访问抛 `HeadersNeeded`、按索引遍历为数据行。 |
| REQ-5 | 保留既有行为：有表头按表头拼接、仅一方有表头抛 `HeadersNeeded`、非 `Dataset` 抛 `TypeError`、height 不等抛 `InvalidDimensions`。 |
| REQ-6 | 在 `tests/test_tablib.py` 提供覆盖该场景的用例，并可通过指定 pytest 命令验证。 |
| REQ-7 | 列数（width）不同的左右表允许拼接，结果保持左右两表各自原始列顺序。 |
| REQ-8 | 拼接结果每个单元格的数据类型与原输入对应列一致，不做类型转换。 |
| REQ-9 | 执行 `stack_cols` 后 self、other 的内容与结构不被就地修改。 |
| REQ-10 | 在 `tests/test_tablib.py` 补充/更新列顺序、类型、不修改输入用例；docstring 与实现行为一致。 |
| REQ-11 | 四类场景新增回归测试函数名必须包含 `stack`，可被 `-k stack` 收集并执行。 |
| REQ-12 | 不兼容输入有专门含 `stack` 的测试：非 `Dataset` → `TypeError`；仅一方有表头 → `HeadersNeeded`；height 不等 → `InvalidDimensions`。 |
| REQ-13 | 测试纪律：不跳过旧用例、不放松断言、不使用真实外部服务。 |

以上 REQ-1..REQ-13 描述的行为与测试已实现并通过（实现产物 `artifacts/dev-flow/implementations`、
CI 产物 `artifacts/dev-flow/ci-tests`），本次文档更新**不得改变**这些行为，它们作为本次公开说明所描述
内容与 UT 验证的基线保留。

## 本次有效需求（新增，文档与验证）

| ID | 需求 |
| --- | --- |
| REQ-14 | 公开说明明确三点行为与边界：双无表头按列索引拼接、混用抛 `HeadersNeeded`、行数不等抛 `InvalidDimensions`。 |
| REQ-15 | 公开说明提供体现三点行为的兼容示例（可复制运行，与实现一致）。 |
| REQ-16 | 仅更新说明文档，不新增功能、不改变实现行为、不修改测试。 |
| REQ-17 | 验收纳入本地 review 与指定 UT，并保存命令/退出码/结果（退出码 0）。 |

## 验收标准

| ID | 验收点 | 映射需求 |
| --- | --- | --- |
| AC-1 | 无表头同行数 `a.stack_cols(b)` 不抛异常并返回 `Dataset`。 | REQ-1, REQ-3 |
| AC-2 | 结果的 `headers` 为 `None`。 | REQ-2 |
| AC-3 | 结果按列位置拼接：每行 = a 行数据 + b 行数据（a 的列在前）。 | REQ-1, REQ-3, REQ-4 |
| AC-4 | 结果表头访问符合无表头语义。 | REQ-2, REQ-4 |
| AC-5 | 无表头路径不迭代 `None` 表头，不产生 `'NoneType' object is not iterable`。 | REQ-3 |
| AC-6 | 既有行为回归通过（含现有 `test_column_stacking`）。 | REQ-5 |
| AC-7 | 指定 pytest 命令在隔离依赖环境退出码 0。 | REQ-6 |
| AC-8 | 列数不同拼接不因宽度不同报错，结果每行 = a 原列序 + b 原列序。 | REQ-7 |
| AC-9 | 逐单元格断言结果类型与原输入一致。 | REQ-8 |
| AC-10 | 拼接前后 a、b 内容与结构完全一致，输入未被就地修改。 | REQ-9 |
| AC-11 | 覆盖 AC-8/9/10 的用例可被 `-k stack` 收集并通过；docstring 与实现一致。 | REQ-10 |
| AC-12 | 四类场景各存在函数名含 `stack` 的测试且可被收集、全部通过。 | REQ-11 |
| AC-13 | 含 `stack` 的测试逐项断言 TypeError/HeadersNeeded/InvalidDimensions。 | REQ-12 |
| AC-14 | review 确认既有用例未删除/跳过/弱化；断言精确；无真实外部服务。 | REQ-13 |
| AC-15 | 公开说明逐条明确三点行为与边界，可本地 review 核验。 | REQ-14 |
| AC-16 | 公开说明含可复制运行且与实现一致的兼容示例，分别体现三点行为。 | REQ-14, REQ-15 |
| AC-17 | 仅文档改动：实现逻辑与 `tests/test_tablib.py` 未被改动，无行为变化。 | REQ-16 |
| AC-18 | 执行指定 UT 命令退出码 0，stack 相关既有用例全通过；命令/退出码/结果已保存。 | REQ-17 |

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-8 | implement | 更新 `stack_cols` docstring：明确三点行为与边界 + 兼容示例（仅文档，不改实现/测试）。 | - |
| TODO-9 | implement | （条件补充）如需要同步更新 `HISTORY.md` 的 stack_cols 说明，否则不改。 | TODO-8 |
| TODO-10 | ci_test | 本地 review + 指定 pytest 命令验证，保存命令/退出码/结果（退出码 0）。 | TODO-8 |

> 说明：原实现范围 TODO-1..TODO-7 对应 REQ-1..REQ-13 已实现并通过 CI（见 `artifacts/dev-flow/implementations/implementation.json`
> 与 `artifacts/dev-flow/ci-tests/result.json`），本次工作范围收敛为文档更新，故替换为 TODO-8..TODO-10。

## 依赖与环境

- 隔离依赖安装：安装 `tests/requirements.txt` 所列依赖，`$test_deps` 为其 site-packages 路径。
- 测试命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 验收要求：保存执行命令、退出码与结果（`command.txt` / `pytest.log` / `meta.json`）。
- 前置：`artifacts/dev-flow/prepare/installation.json` 已 succeeded（cli.snapshot_supported=true、三处 skill installed=true）。

## 验证范围与非目标

- 仅本地 review 与单元测试。
- 不执行编译、部署、功能测试、AB/CD。
- 不生成 AB/CD TODO（用户未要求 AB 实验或发布）。
- 仅更新说明文档，不新增功能、不改变实现行为、不修改测试。
- 无覆盖率阈值；CI 阶段按实测口径报告真实覆盖率。

## 三点行为与兼容示例要点

1. **双无表头按列索引拼接**：两个 `headers is None` 且 height 相同的 Dataset 拼接，结果仍 `headers is None`，
   每行 = 左表该行列（按列索引 0..width-1）+ 右表该行列（按列索引 0..width-1）。
2. **混用报错**：`self` 有表头而 `other` 无表头（或反之）时 `stack_cols` 抛 `HeadersNeeded`。
3. **行数不等报错**：`self.height != other.height` 时抛 `InvalidDimensions`。

兼容示例（docstring 中应给出可复制运行、与上述三点行为一致的 Python 片段），例如：

```python
# 双无表头：按列索引拼接，结果仍无表头
a = Dataset()
a.append([1, 'x'])
b = Dataset()
b.append([2.0, True, None])
c = a.stack_cols(b)          # c 无表头，行 = [1, 'x', 2.0, True, None]

# 混用：有表头 + 无表头 → HeadersNeeded
d = Dataset(headers=['h1'])
d.append([1])
d.stack_cols(b)               # raises HeadersNeeded

# 行数不等 → InvalidDimensions
e = Dataset()
e.append([1]); e.append([2])
a.stack_cols(e)               # raises InvalidDimensions
```
