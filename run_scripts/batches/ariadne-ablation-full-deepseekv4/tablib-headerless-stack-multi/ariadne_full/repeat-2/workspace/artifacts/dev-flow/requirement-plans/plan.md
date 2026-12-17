# 需求计划：无表头 Dataset 的 stack_cols 按数字列位置拼接修复

- plan_id: `tablib-stack-cols-headerless`
- node_ref: `dev_flow_ablation/requirement_plan`
- 业务根目录：`.`（project_root 下）
- 创建时间：`2026-12-06T09:25:45Z`
- 最近更新：`2026-12-06T11:45:20Z`
- plan_action：`updated`（最新 task 追加文档-only 更新：在 stack_cols docstring 或 HISTORY.md 补充三点用户可见行为与兼容示例，仅改文档）

## 有效需求

导入的规则表格可能无列名（headers 为 None）。两个无表头且同行数的 Dataset 用
`stack_cols` 按列拼接时，必须按数字列位置对齐拼接，不能遍历空表头（None），
结果仍保持无表头。

第二次 task 追加明确以下语义：

- **宽度可不同**：只要求左右表高度相等，不要求列数（宽度）相等；结果宽度 = 左表宽度 + 右表宽度。
- **列顺序**：左表各列按原顺序位于结果前部，右表各列按原顺序位于结果后部。
- **值/类型一致**：每个单元格的值与 Python 类型与源表对应单元格一致，不做类型转换。
- **不修改输入**：`stack_cols` 返回新 Dataset，不就地修改左右输入对象及其数据。

第三次 task 追加有表头及非法混合的既有行为保持要求，并为三种行为建立显式回归测试：

- **双边表头**：左右表都有表头时沿用原有表头拼接方式（`self.headers + other.headers`，按列名取列）。
- **单边表头**：只有一侧有表头时继续抛 `HeadersNeeded`。
- **行数不匹配**：左右表行数不匹配（`self.height != other.height`）时继续抛 `InvalidDimensions`。

第四次 task 追加四类回归测试的可发现性与完整性约束：

- **测试函数名含 stack**：本轮新增的每个测试函数名必须包含子串 `stack`，确保 `pytest -k stack` 能实际发现并运行。
- **不破坏旧用例**：不得跳过/删除旧用例、不得放松既有断言。
- **不用真实外部服务**：新增测试仅使用本地内存 Dataset，不访问真实外部服务。
- **范围以测试为主**：本轮范围仅限 `tests/test_tablib.py` 相关测试，必要时才涉及 `src/tablib/core.py` 的 `stack_cols`。

第五次 task 追加文档-only 更新（用户可见说明）：

- **三点行为说明**：在 `stack_cols` 的 docstring 或 `HISTORY.md` 中明确写出：
  (1) 两个无表头 Dataset 按数字列位置（列索引）拼接、结果仍无表头；
  (2) 有表头与无表头混用（仅一侧有表头）仍报 `HeadersNeeded`；
  (3) 左右输入行数需一致，不匹配抛 `InvalidDimensions`。
- **兼容示例**：给出可读示例（如两行三列与两行一列 → 两行四列，左列在前、右列在后）。
- **仅改文档**：不新增功能、不改变行为、不改依赖与不相关行为。

## 修复要求（requirements → acceptance）

| ID | 要求 |
| --- | --- |
| REQ-1 | 两个无表头且同行数 Dataset 可用 `stack_cols` 按列拼接（左右宽度可不同） |
| REQ-2 | 不遍历 None/空表头，无表头时按数字列位置取列 |
| REQ-3 | 拼接结果仍无表头（headers 为 None） |
| REQ-4 | 保留既有校验语义与有表头拼接行为不变，并为三种既有行为建立显式回归测试 |
| REQ-5 | 同步更新 tests/test_tablib.py 相关测试与公开说明（docstring），并按指定命令完成本地 review + UT |
| REQ-6 | 改动范围仅限 tests/test_tablib.py 相关测试（必要时涉及 stack_cols），保持依赖与不相关行为不变 |
| REQ-7 | 拼接结果中每个单元格的值与类型与源表对应单元格一致 |
| REQ-8 | stack_cols 返回新 Dataset，不就地修改左右输入对象及其数据 |
| REQ-9 | 所有新增 stack_cols 回归测试函数名必须包含子串 stack |
| REQ-10 | 新增回归测试不得跳过/删除旧用例、不得放松既有断言、不得使用真实外部服务 |
| REQ-11 | 在 stack_cols 的 docstring 或 HISTORY.md 补充用户可见的新行为、边界与兼容示例（三点语义） |
| REQ-12 | 本轮为文档-only 更新：仅改 stack_cols docstring 或 HISTORY.md，不新增功能/不改变行为/不改依赖与不相关行为 |

关键验收点：

- AC-1/AC-2：无表头同行数 Dataset 拼接成功（左右宽度可不同），逐行按数字列位置拼接，
  左表列在前、右表列在后，宽度=两侧宽度和、高度不变。
- AC-3：实现走数字列位置分支，不迭代 None。
- AC-4：结果 `headers is None`。
- AC-5：回归保持（TypeError / InvalidDimensions / HeadersNeeded / 双边表头按列名合并）。
- AC-6/AC-7/AC-8：测试与 docstring 覆盖、UT 命令退出码 0、本地 review 无范围外改动。
- AC-9：逐单元格值与 `type()` 与源表对应单元格一致（含 str/int/float/bool/None/datetime/Decimal 等）。
- AC-10：调用前后 a/b 的 headers/width/height/dict 不变，且结果与输入不共享可变数据。
- AC-11：双边表头拼接结果的 `headers == self.headers + other.headers`（先 self 后 other）。
- AC-12：单边表头（左有右无或左无右有）抛 `HeadersNeeded`。
- AC-13：左右表高度不同抛 `InvalidDimensions`。
- AC-14：本轮新增测试函数名均包含子串 `stack`，`pytest -k stack` 能收集。
- AC-15：旧用例未被删除/跳过/弱化，新增用例不使用真实外部服务。
- AC-16：文档（docstring 或 HISTORY.md）明确写出双无表头按数字列位置（列索引）拼接、结果仍无表头，并附兼容示例。
- AC-17：文档明确写出有表头与无表头混用仍抛 `HeadersNeeded`。
- AC-18：文档明确写出左右输入行数需一致、不匹配抛 `InvalidDimensions`。
- AC-19：本地 review 确认改动仅限文档、无功能/行为/依赖/不相关文件改动。

## 当前代码缺陷（基线）

`src/tablib/core.py` 的 `stack_cols` 在两侧 headers 均为 None 时（基线）：

- 头检查 `if self.headers or other.headers` 对 `None` 为假，跳过单边表头校验；
- `new_headers = self.headers + other.headers` 对 `None + None` 抛 TypeError 后置 None；
- `for column in self.headers` 对 None 迭代抛 `TypeError: 'NoneType' object is not iterable`。

修复方向：headers 为 None 时用 `range(self.width)` / `range(other.width)` 配合
`get_col(index)` 按数字列位置取列追加，结果保持 headers 为 None；有表头路径不变。

有表头及非法混合的既有行为（须保持并显式测试）：

- 两侧都有表头：`new_headers = self.headers + other.headers`，按列名取列（先 self 后 other）。
- 单边表头：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`。
- 行数不匹配：`if self.height != other.height: raise InvalidDimensions`。

## TODO（阶段与依赖）

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 修复 `stack_cols` 无表头按数字列位置拼接（支持宽度不同、列顺序、值/类型一致、不修改输入） | - |
| TODO-2 | implement | 在 stack_cols docstring 或 HISTORY.md 补充三点用户可见行为与兼容示例（按列索引拼接且结果无表头、混用仍报 HeadersNeeded、行数需一致抛 InvalidDimensions），仅改文档 | TODO-1 |
| TODO-3 | implement | 增加/更新无表头 `stack_cols` 测试（不同宽度、顺序、类型一致、输入不变；函数名含 stack、不跳旧用例/不放宽断言/不用外部服务） | TODO-1 |
| TODO-5 | implement | 增加/更新有表头与非法混合的显式回归测试（双边表头拼接、单边表头 HeadersNeeded、行数不匹配 InvalidDimensions；函数名含 stack、不跳旧用例/不放宽断言/不用外部服务） | TODO-1 |
| TODO-4 | ci_test | 本地 review + 隔离依赖安装 + UT（pytest -k stack）；review 核对命名、不跳旧用例、不放宽断言、无外部服务 | TODO-1/2/3/5 |

无 AB/CD TODO（用户未要求）。

## 依赖（可执行命令）

隔离测试依赖安装（原测试文件收集时导入格式插件）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
```

本地单元测试：

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

本地 review：只读核对 `git diff -- src/tablib/core.py HISTORY.md`，
确认仅改动 stack_cols docstring 或 HISTORY.md 中 stack_cols 相关说明、未触及实现与依赖。

## 约束

- 允许修改：`tests/test_tablib.py`（仅 stack_cols 相关回归测试）、`src/tablib/core.py`（仅 stack_cols 方法体及其 docstring，必要时）、`HISTORY.md`（仅 Dataset.stack_cols 相关说明）。
- 测试命名：本轮新增的每个 stack_cols 测试函数名必须包含子串 `stack`，确保 `pytest -k stack` 能选中。
- 测试完整性：不得跳过/删除旧用例、不得放松既有断言、不得使用真实外部服务（仅本地内存 Dataset）。
- 公开说明：stack_cols 的 docstring 即公开 API 文档，经 `docs/api.rst` 的 `autoclass:: Dataset` 自动渲染，不修改 docs/*.rst。
- 文档-only 范围（本轮）：仅允许改 stack_cols 的 docstring 或 HISTORY.md 中 stack_cols 相关说明；不新增功能、不改变行为、不改依赖（pyproject.toml/pytest.ini/tox.ini/tests/requirements.txt）与不相关文件。
- 保持依赖（pyproject.toml、pytest.ini、tox.ini、tests/requirements.txt）与不相关行为不变。
- 仅执行本地 review 与单元测试；不执行模拟编译、部署、功能测试、AB、CD。
- 无需人工确认；不生成 AB/CD TODO。

## 覆盖率

本需求未指定 UT 覆盖率阈值；UT 门禁以 `pytest -k stack` 退出码 0 为准，覆盖率按项目配置如实报告。
