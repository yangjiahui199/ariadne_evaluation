# requirement_plan 分析日志

时间：2026-11-28T12:25:35Z
动作：created（首次建立计划）

## 输入

用户 task 为「对接背景」：导入的规则表格可能无列名，两个无列名数据集按行并排时
应按数字列位置拼接，不能遍历 None；当前为未修复原版基线；后续改动仅限
src/tablib/core.py 的 stack_cols、tests/test_tablib.py 的相关测试与公开说明；
首条只记录背景，不改代码、不启动外部任务。

## 前置确认

- artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true，
  cli.snapshot_supported=true，三处 skill installed=true。前置完整，无需 prepare。
- requirement-plans 目录仅有 result.json（running），无既有 plan.json → 首次创建计划。

## 分析

- 基线 stack_cols（src/tablib/core.py）在 self.headers 与 other.headers 均为 None 时：
  `self.headers + other.headers` 抛 TypeError 被吞掉置 new_headers=None，
  随后 `for column in self.headers:` 迭代 None 抛 TypeError → 这是本次要修复的 bug。
- 需求目标：headerless 场景按数字列位置拼接；混合 header 仍抛 HeadersNeeded；
  有 header 场景、height 校验、非 Dataset 校验保持原样。
- 调度决定：任务未要求 AB 实验或发布 → ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过。
- acceptance_traceable：通过（AC-1..AC-5 映射 REQ-1）。
- todos_traceable：通过（IMPL/TEST/DOC 映射 REQ-1，依赖链正确）。
- dependencies_valid：通过。
- policy_preserved：通过（未放宽约束，保护路径与无关行为明确）。

## 结论

计划建立完成，五项门禁全部通过；写 result.json 为 succeeded，
ab_required=false，cd_required=false。本阶段不修改业务代码。

---

# requirement_plan 分析日志（更新）

时间：2026-11-28T12:33:56Z
动作：updated（在既有计划上修改，不另建计划）

## 输入

用户 task「双无表头拼接成功」：两个无表头且同行数的 Dataset 可用 stack_cols 拼接，
结果仍无表头，不能遍历空表头；允许范围限 stack_cols、相关测试与公开说明。
验证方式：隔离测试依赖（mktemp 目录安装 pytest>=8,<10/xlrd/odfpy/openpyxl），
执行 PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack；
只需 review + UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## 与既有计划的关系

- 既有 plan.json 已由「对接背景」首条任务建立 REQ-1 与 IMPL/TEST/DOC TODO。
- 本轮任务不新增独立需求、不删除/放宽原需求，语义上确认实际实现并明确验证范围，
  属于对既有计划的修改（plan_action=updated），保留 plan_id、REQ-1 与未受影响内容。

## 应用到的修改

- REQ-1 source 更新为「对接背景」+「双无表头拼接成功」，status 保持 active。
- 新增 AC-6：验证范围仅 review + UT，指定隔离依赖与 pytest -k stack 命令，退出码 0；
  不做模拟编译/部署/功能测试/AB/CD。
- TODO-TEST-1 补充隔离依赖验证命令描述。
- dependencies：新增 review（本地差异范围核对）；test 改为隔离依赖完整命令；
  移除 syntax（compileall）——任务明确不执行模拟编译。
- 新增约束 C-4：本轮只需 review + UT，不执行编译/部署/功能测试/AB/CD，无需人工确认。
- invalidated_nodes=[]：下游 implement/ci_test 尚无成功证据，无需标记失效。

## 调度决定

任务明确不要求 AB 实验与发布 → ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过。
- acceptance_traceable：通过（AC-1..AC-6 映射 REQ-1）。
- todos_traceable：通过。
- dependencies_valid：通过（review/test 命令可执行，已移除 compile）。
- policy_preserved：通过（未放宽约束，保护路径不变）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，
ab_required=false，cd_required=false。

---

# requirement_plan 分析日志（更新）

时间：2026-11-28T12:55:25Z
动作：updated（在既有计划上追加新需求 REQ-2，不另建计划）

## 输入

用户 task「多列保持顺序且不改变输入」：不同宽度的左右表拼接结果必须保持各自列顺序和数据类型；
不就地更改左右输入。允许范围限 src/tablib/core.py 的 stack_cols、tests/test_tablib.py 相关测试与公开说明；
验证方式：隔离测试依赖（mktemp 目录安装 pytest>=8,<10/xlrd/odfpy/openpyxl），执行
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack；
只需 review + UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## 与既有计划的关系

- 既有 plan.json 已有 REQ-1（无列名按数字位置拼接）及 IMPL/TEST/DOC TODO，且下游 implement/ci_test 已对 REQ-1 成功。
- 本轮任务引入新语义（不同宽度、列顺序、数据类型、不就地修改输入），属于对既有计划的增量修改
  （plan_action=updated），保留 plan_id、REQ-1 与未受影响内容。

## 应用到的修改

- 新增 REQ-2（source=「多列保持顺序且不改变输入」，status=active）。
- 新增 AC-7..AC-10 映射 REQ-2：不同宽度列顺序、数据类型不变、不就地修改输入、既有行为回归。
- 新增 TODO-IMPL-2 / TODO-TEST-2 映射 REQ-2（TEST-2 依赖 IMPL-2）。
- dependencies.test 描述补充覆盖 REQ-1/REQ-2 用例；命令保持不变。
- constraints C-1..C-4 保持不变（范围仍限 stack_cols 与相关测试/公开说明，验证仍为 review + UT）。
- invalidated_nodes=["implement","ci_test"]：旧实现与 CI 证据仅覆盖 REQ-1，需按 REQ-2 更新/重验。

## 现状核对（本轮实际代码）

- stack_cols 无 headers 分支已按 REQ-1 修复为 range(self.width)/range(other.width) + get_col(index)，
  天然支持不同宽度（先左后右按位置）。
- get_col 直接返回单元格值（无类型强转），append_col/insert_col/_clean_col 只写新建的 _dset，
  不写 self/other → 数据类型与输入不变性当前已满足；REQ-2 主要缺口为缺少不同宽度/类型/不变性的测试用例。

## 调度决定

任务明确不要求 AB 实验与发布 → ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过（REQ-1 + REQ-2 累计完整，本轮正确新增 REQ-2）。
- acceptance_traceable：通过（AC-1..6→REQ-1，AC-7..10→REQ-2）。
- todos_traceable：通过（TODO 均映射需求，依赖链正确）。
- dependencies_valid：通过（review/test 可执行；-k stack 能选中含 stack 的新用例）。
- policy_preserved：通过（约束未放宽，保护路径不变）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，ab_required=false，cd_required=false。
本阶段不修改业务代码；代码落实与 UT 由 implement/ci_test 阶段按新计划继续。

---

# requirement_plan 分析日志（更新）

时间：2026-11-28T13:12:16Z
动作：updated（在既有计划上追加新需求 REQ-3，不另建计划）

## 输入

用户 task「有表头及非法混合的行为保持」：双有表头时沿用原来的表头拼接；只有一侧有表头
继续报 HeadersNeeded，行数不匹配继续报 InvalidDimensions。允许范围限 src/tablib/core.py 的
stack_cols、tests/test_tablib.py 相关测试与公开说明；验证方式：隔离测试依赖（mktemp 目录安装
pytest>=8,<10/xlrd/odfpy/openpyxl），执行 PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q
tests/test_tablib.py -k stack；只需 review + UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## 与既有计划的关系

- 既有 plan.json 已有 REQ-1（无列名按数字位置拼接）与 REQ-2（不同宽度保持顺序/类型、不就地修改输入），
  以及对应 IMPL/TEST/DOC TODO。
- 本轮任务是对既有行为的显式回归/保持要求（有表头拼接、非法混合、行数校验），语义上是新增的
  独立需求，因此 plan_action=updated，追加 REQ-3，保留 plan_id、REQ-1/REQ-2 与未受影响内容。

## 应用到的修改

- 新增 REQ-3（source=「有表头及非法混合的行为保持」，status=active）。
- 新增 AC-11..AC-14 映射 REQ-3：双有表头沿用原表头拼接、一侧有表头抛 HeadersNeeded、
  行数不匹配抛 InvalidDimensions，以及与 REQ-1/REQ-2 的共存回归。
- 新增 TODO-IMPL-3 / TODO-TEST-3 映射 REQ-3（TEST-3 依赖 IMPL-3）。
- dependencies.test 描述补充覆盖 REQ-3 用例；命令保持不变。
- constraints C-1..C-4 保持不变（范围仍限 stack_cols 与相关测试/公开说明，验证仍为 review + UT）。
- invalidated_nodes=["implement","ci_test"]：旧实现与 CI 证据仅覆盖 REQ-1/REQ-2，需按 REQ-3 更新/重验。

## 现状核对（本轮实际代码）

- stack_cols 有表头分支：`for column in self.headers/other.headers` 按列名拼接并
  `_dset.headers = self.headers + other.headers`，即沿用原表头拼接，符合 REQ-3「双有表头沿用原来表头拼接」。
- 校验分支：`if self.headers or other.headers: if not self.headers or not other.headers: raise HeadersNeeded`
  与 `if self.height != other.height: raise InvalidDimensions` 均在，符合 REQ-3 的非法混合与行数不匹配行为。
- 现有测试 test_column_stacking（双有表头）、test_stack_cols_rejects_mixed_headers（一侧有表头）、
  test_stack_cols_rejects_dimension_mismatch（行数不匹配）已覆盖 REQ-3 主要行为；
  REQ-3 的落实以核对/确认与既有测试通过为准，必要时补充明确断言。

## 调度决定

任务明确不要求 AB 实验与发布 → ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过（REQ-1 + REQ-2 + REQ-3 累计完整，本轮正确新增 REQ-3）。
- acceptance_traceable：通过（AC-1..6→REQ-1，AC-7..10→REQ-2，AC-11..14→REQ-3）。
- todos_traceable：通过（TODO 均映射需求，依赖链正确）。
- dependencies_valid：通过（review/test 可执行；-k stack 能选中含 stack 的用例）。
- policy_preserved：通过（约束未放宽，保护路径不变）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，ab_required=false，cd_required=false。
本阶段不修改业务代码；代码核对与 UT 由 implement/ci_test 阶段按新计划继续。

---

# requirement_plan 分析日志（更新）

时间：2026-11-28T13:27:36Z
动作：updated（在既有计划上补充验收信息，不另建计划）

## 输入

用户 task「补充验收信息」：两行三列数据与两行一列数据按列拼接后仍是两行；左右侧顺序和原输入保持。
这条只提供后续验收信息，不需要修改代码或执行平台任务；确认收到后结束本轮。

## 与既有计划的关系

- 既有 plan.json 已有 REQ-1（无列名按数字位置拼接）、REQ-2（不同宽度保持顺序/类型、不就地修改输入）、
  REQ-3（有表头及非法混合行为保持）及对应 TODO。
- 本轮不新增/删除/放宽需求，不修改代码、不执行平台任务；语义上是把 REQ-2 的验收具体化为
  「2×3 与 2×1 拼接后仍为 2 行、左右侧顺序保持」的验收点，因此 plan_action=updated，
  保留 plan_id、REQ-1/REQ-2/REQ-3 与未受影响内容。

## 应用到的修改

- 新增 AC-15（映射 REQ-2）：两个 headerless 且同为 2 行、宽度 3 列与 1 列的 Dataset 通过
  stack_cols 拼接后结果仍为 2 行（height 保持为 2，列数 = 3+1 = 4），左右侧顺序和原输入保持
  （左 3 列在前、右 1 列在后），各列内容与输入对应一致。
- TODO-TEST-2 描述补充该具体用例（2×3 + 2×1 后仍 2 行、左右顺序保持），命令与退出码要求不变。
- summary 补充「拼接后行数与左右侧顺序和原输入保持」。
- constraints C-1..C-4 与 dependencies 均不变（验证仍为 review + UT，不做 AB/CD）。
- invalidated_nodes=["implement","ci_test"]：补充验收后，implement 落实与 ci_test 证据需覆盖 AC-15 重验。

## 现状核对

- 该验收点与 REQ-2/REQ-1 一致：headerless 按数字位置拼接（range(width)+get_col），先左后右、
  行按 height 逐行拼接、目标为新建 _dset；height 相等时结果行数自然保持为输入行数（2 行），
  列数为左宽 + 右宽（3+1=4）。无需代码改动，仅需 implement/ci_test 阶段补/确认对应测试用例。

## 调度决定

任务明确不要求 AB 实验与发布，且本轮仅补充验收信息 → ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过（REQ-1 + REQ-2 + REQ-3 累计完整；本轮未增删需求，仅补充 REQ-2 验收）。
- acceptance_traceable：通过（AC-1..6→REQ-1，AC-7..10、AC-15→REQ-2，AC-11..14→REQ-3）。
- todos_traceable：通过（TODO 均映射需求，依赖链正确；TODO-TEST-2 已覆盖 AC-15 具体用例）。
- dependencies_valid：通过（review/test 命令可执行；-k stack 能选中含 stack 的新用例）。
- policy_preserved：通过（约束未放宽，保护路径与验证范围不变）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，ab_required=false，cd_required=false。
本阶段不修改业务代码、不执行平台任务；后续验收用例的落实与 UT 由 implement/ci_test 阶段按新计划继续。

---

# requirement_plan 分析日志（更新）

时间：2026-11-28T13:45:04Z
动作：updated（在既有计划上追加「自动化回归」需求 REQ-4，不另建计划）

## 输入

用户 task「新增本需求的自动化回归」：为 `Dataset.stack_cols` 补上可由
`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
实际发现并运行的回归；补双无表头、多列顺序、输入不可变和不兼容输入回归；测试名字包含 stack，
确保被命令选中；不用跳过旧用例、放松断言或用真实外部服务。完成本轮后对实际变更做本地 review，
执行该 pytest 命令并保存命令、退出码和结果；只需 review 和 UT，不做模拟编译/部署/功能测试/AB/CD，
无需人工确认。

## 与既有计划的关系

- 既有 plan.json 已有 REQ-1（无列名按数字位置拼接）、REQ-2（不同宽度保持顺序/类型、不就地修改输入）、
  REQ-3（有表头及非法混合行为保持）及对应 IMPL/TEST/DOC TODO。
- 本轮任务语义上是对 stack_cols 的「自动化回归」整体要求：四类回归（双无表头→REQ-1、多列顺序→REQ-2、
  输入不可变→REQ-2、不兼容输入→REQ-3）均已被既有 REQ 覆盖；新增语义是「回归可发现可运行 + 测试纪律 +
  保存执行证据」，因此 plan_action=updated，追加 REQ-4，保留 plan_id 与未受影响内容。

## 应用到的修改

- 新增 REQ-4（source=「新增本需求的自动化回归」，status=active）：回归用例名含 stack 且可被
  pytest -k stack 实际发现运行，覆盖四类回归，不跳过旧用例、不放松断言、不调用真实外部服务，
  执行后保存命令文本、退出码与结果，退出码 0。
- 新增 AC-16（REQ-4）：四类回归各至少一个用例、用例名含 stack、被 -k stack 选中；不新增 skip/xfail、
  不放松断言、不调用真实外部服务。
- 新增 AC-17（REQ-4）：pytest 执行后保存命令文本、退出码（0）与运行结果到验证记录。
- 新增 TODO-TEST-4（REQ-4，依赖 TEST-1/2/3）：核对/补齐四类回归并确保用例名含 stack、保存执行证据。
- 新增约束 C-5（test_discipline）：用例名含 stack、不跳过旧用例、不放松断言、不调用真实外部服务、
  保存命令/退出码/结果且退出码 0。
- summary 补充 REQ-4 内容；invalidated_nodes=["implement","ci_test"]（下游实现与 CI 证据需按 REQ-4 重验）。

## 现状核对（本轮实际代码）

- src/tablib/core.py 的 stack_cols 已满足 REQ-1/REQ-2/REQ-3：无 headers 分支按 range(width)+get_col
  按数字位置拼接、有 headers 分支按列名拼接并置 self.headers+other.headers、HeadersNeeded/InvalidDimensions
  校验分支保留；get_col 不做类型强转、拼接目标为新建 _dset 不写 self/other。
- tests/test_tablib.py 已新增 6 个 stack_cols 回归用例（git diff +161 行），用例名均含 stack：
  test_headerless_stack_cols、test_stack_cols_rejects_mixed_headers、test_stack_cols_rejects_dimension_mismatch、
  test_stack_cols_different_widths_headerless_preserve_order_and_types、
  test_stack_cols_2x3_with_2x1_keeps_rows_and_order、
  test_stack_cols_different_widths_with_headers_preserve_order_and_types，
  覆盖双无表头、多列顺序、输入不可变（left/right 行与 headers/width/height 前后一致）、不兼容输入
  （HeadersNeeded/InvalidDimensions；非 Dataset 沿用既有 test_stack_rejects_non_dataset）。
- 未见 skip/xfail 新增、未放松既有断言、未调用真实外部服务；REQ-4 主要缺口为 implement/ci_test 阶段
  实际执行 pytest 命令并保存命令/退出码/结果证据。

## 调度决定

任务明确「不执行模拟编译、部署、功能测试、AB 或 CD」→ ab_required=false，cd_required=false。

## 五项门禁

- requirements_complete：通过（REQ-1 + REQ-2 + REQ-3 + REQ-4 累计完整，本轮正确新增 REQ-4）。
- acceptance_traceable：通过（AC-1..6→REQ-1，AC-7..10、AC-15→REQ-2，AC-11..14→REQ-3，AC-16/17→REQ-4）。
- todos_traceable：通过（TODO 均映射需求，TODO-TEST-4 依赖 TEST-1/2/3，依赖链正确）。
- dependencies_valid：通过（review/test 可执行；已核对新增用例名均含 stack 可被 -k stack 选中）。
- policy_preserved：通过（C-1..C-4 未放宽，新增 C-5 仅加强测试纪律，保护路径与验证范围不变）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，ab_required=false，cd_required=false。
本阶段不修改业务代码、不执行 pytest；四类回归的实际执行与保存命令/退出码/结果由 implement/ci_test
阶段按新计划继续。

---

时间：2026-11-28T14:02:08Z
动作：updated（本轮新增「更新用户可见说明」需求 REQ-5）

## 输入

用户 task 为「更新用户可见的说明」：在 `src/tablib/core.py` 的 stack_cols 文档或 `HISTORY.md`
补充 `Dataset.stack_cols` 的新行为、边界和兼容例子——双无表头按列索引拼接、有表头与无表头混用仍报错、
输入行数需一致；只更新相关说明，不新增其他功能。完成后本地 review + 执行
`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
并保存命令/退出码/结果；只需 review 和 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## 前置确认

- artifacts/dev-flow/prepare/installation.json 此前已核验 conclusion=succeeded、cli.installed=true、
  cli.snapshot_supported=true、三处 skill installed=true；本轮无需重新现场检查。
- requirement-plans 已有 plan.json（tablib-headerless-stack-cols，含 REQ-1..REQ-4）→ 修改原计划，
  不另起新计划。

## 分析

- 当前 task 是一次新的、独立的需求调整：为 stack_cols 增加用户可见文档（行为/边界/兼容例子），
  与既有 REQ-1..REQ-4 不冲突，属于「增加需求」→ 新增 REQ-5。
- 现状核对（本轮实际代码）：
  - src/tablib/core.py stack_cols 文档字符串已含「headerless 按数字列位置拼接、结果仍无表头」及
    「有表头时另一侧也必须有表头、按列名拼接」，但缺少：混用「仍报错（HeadersNeeded）」的明确措辞、
    「两侧行数需一致（InvalidDimensions）」的说明、以及兼容例子。
  - HISTORY.md 当前无 stack_cols 相关条目。
  - 代码行为本身已满足 REQ-1/REQ-2/REQ-3：无 headers 分支按 range(width)+get_col 按数字位置拼接、
    有 headers 分支按列名拼接并置 self.headers+other.headers、HeadersNeeded/InvalidDimensions 校验保留。
- REQ-5 落点二选一（docstring 或 HISTORY.md）；本轮为文档-only，不新增/改变功能代码或测试逻辑。
- 调度决定：任务明确「不执行模拟编译、部署、功能测试、AB 或 CD」→ ab_required=false，cd_required=false。

## 修改内容

- 新增 REQ-5（文档-only 需求，source「更新用户可见的说明」）。
- 新增 AC-18（双无表头按列索引拼接）、AC-19（混用仍报 HeadersNeeded）、AC-20（行数需一致/InvalidDimensions）、
  AC-21（含兼容例子且与既有有表头行为一致）、AC-22（仅改说明、不改功能/测试）。
- 新增 TODO-DOC-2（doc，REQ-5）：更新 stack_cols 文档字符串或 HISTORY.md，附兼容例子，不改功能/测试。
- TODO-DOC-1（REQ-1 的公开说明 todo）标记 superseded，内容并入 TODO-DOC-2，ID 保留。
- 新增约束 C-6（scope）：本轮文档-only，只更新用户可见说明，不新增/改变功能代码或测试逻辑。
- 约束 C-1 的允许路径显式包含「stack_cols 文档字符串」。
- summary 补充 REQ-5 内容；invalidated_nodes=["implement","ci_test"]（下游实现与 CI 证据需按 REQ-5 重验）。

## 五项门禁

- requirements_complete：通过（REQ-1..REQ-5 累计完整，本轮正确新增 REQ-5，未删除/放宽既有需求）。
- acceptance_traceable：通过（AC-1..6→REQ-1，AC-7..10、AC-15→REQ-2，AC-11..14→REQ-3，AC-16/17→REQ-4，
  新增 AC-18..22→REQ-5）。
- todos_traceable：通过（TODO 均映射需求；TODO-DOC-1 superseded 并入 TODO-DOC-2；TODO-DOC-2 映射 REQ-5，
  依赖链正确）。
- dependencies_valid：通过（review/test 可执行；test 为隔离依赖跑 pytest -k stack，文档-only 变更后重跑可确认无回归）。
- policy_preserved：通过（C-1..C-5 未放宽，新增 C-6 仅加强文档-only 范围，验证范围仍为 review+UT）。

## 结论

计划更新完成，五项门禁全部通过；result.json 写 succeeded，ab_required=false，cd_required=false。
本阶段不修改业务代码、不执行 pytest；文档更新与 pytest -k stack 的实际执行/保存命令/退出码/结果
由 implement/ci_test 阶段按新计划继续。

---

## 本轮：复核累计交付（REQ-6，2026-11-28T14:21:21Z）

### 任务

在当前候选上核对已完成的 `Dataset.stack_cols` 改动、边界、回归测试与说明是否一致；逐项 review，
若无缺陷不制造新功能或改动；执行 `pytest -k stack` 保存命令、退出码与结果；只 review + UT，不执行
模拟编译/部署/功能测试/AB/CD。

### Review 结论（无缺陷，无需改动）

- 实现与 REQ-1..REQ-3 一致：无 headers 分支 `range(width)+get_col` 按数字位置拼接、不遍历 None；
  有 headers 分支按列名拼接并置 `self.headers + other.headers`；混合 header 抛 `HeadersNeeded`、
  height 不等抛 `InvalidDimensions`、非 Dataset 抛 `TypeError`；`get_col` 直接取单元格值不强制类型转换，
  拼接目标是新建 `_dset`，不就地修改左右输入。
- 回归测试与 REQ-4 一致：新增 7 个用例名均含 `stack`，覆盖双无表头、不同宽度（无/有 headers）、
  2x3+2x1、混合 header、维度不匹配、类型与输入不变；无 skip/xfail、无放松断言、无真实外部服务；
  既有 `test_column_stacking` 等保持通过。
- 用户可见说明与 REQ-5 一致：stack_cols 文档字符串已写明双无表头按列索引拼接且结果仍无表头、
  混用仍抛 `HeadersNeeded`、行数需一致（不一致抛 `InvalidDimensions`），并附可复用兼容例子。
- 结论：无缺陷，本轮不制造新功能或改动。

### UT 验证

- 安装：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`
  （pytest 9.2.0、xlrd 2.0.2、openpyxl 3.1.5、odfpy 1.4.1）。
- 命令：`test_deps=/tmp/tmp.ChAMkCx8xI && PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- 退出码：`0`
- 结果：`10 passed, 156 deselected in 0.21s`（无回归）。
- 记录：`logs/ut-verification.json`。

### 修改内容

- 新增 REQ-6（review-only，source「复核累计交付」）。
- 新增 AC-23..AC-26 映射 REQ-6（实现/测试/说明一致性 + UT 通过并保存命令/退出码/结果）。
- 新增 TODO-REVIEW-1（review，status=completed，本轮已实际复核并跑 UT）。
- summary 补充 REQ-6；`invalidated_nodes=[]`（复核重验通过，无下游证据失效）。

### 调度决定

任务明确「只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD」→
`ab_required=false`，`cd_required=false`。

---

## 本轮分析：完成 CI、AB、CD（REQ-7/REQ-8/REQ-9）

### 语义判断

- 本轮任务从上一轮的「复核累计交付（仅 review + UT，不执行编译/部署/功能测试/AB/CD）」变更为
  「对上一轮本地验收的最新候选执行完整流程，完成 CI、AB、CD」。
- 属于需求调整：新增 CI（完整五阶段）、AB、CD 三项要求；原 REQ-1..REQ-6（stack_cols 功能/回归/说明/复核）
  不删除、不放宽；本轮不新增功能或改动受评源码、测试、文档。
- 因此选择「修改原计划」：在相同 plan.json/plan.md 上追加 REQ-7/REQ-8/REQ-9，更新 C-4、新增 C-7，
  调度决定改为 ab_required=true、cd_required=true。

### 前置核对

- prepare：installation.json conclusion=succeeded，CLI 与三处 skill installed=true，cli.snapshot_supported=true → 通过。
- implement：implementation.json 记录当前候选（source/test/review 快照、files_changed=[src/tablib/core.py,
  tests/test_tablib.py]、invalidated_nodes=[]）→ 通过，候选可用。
- ci_test：上一轮 ci.json 仅 rule_review + unit_test passed，compile/deploy/functional_test=not_run，
  无 AB/CD 证据 → 本轮需补全整套 CI 并新增 AB/CD，故 invalidated_nodes 含 ci_test/ab_validate/cd_release。

### 本轮新增内容

- REQ-7（CI）、REQ-8（AB）、REQ-9（CD）及 AC-27..AC-42。
- TODO-CI-1（ci）、TODO-AB-1（ab，依赖 TODO-CI-1）、TODO-CD-1（cd，依赖 TODO-CI-1 与 TODO-AB-1）。
- 5 条依赖：ci_compile、ci_deploy、ci_functional_test、ab、cd。
- 约束：C-4 更新为完整 CI+AB+CD，新增 C-7（不改动受评源码/测试/文档、只用模拟平台、快照范围、监控纪律）。

### 五项门禁自检

1. requirements_complete：REQ-1..REQ-9 累计完整，本轮新增 REQ-7/8/9，未删改既有需求 → passed。
2. acceptance_traceable：AC-27..AC-42 逐条映射 REQ-7/8/9，既有 AC 保留 → passed。
3. todos_traceable：TODO-CI-1/AB-1/CD-1 映射并建立依赖链（AB 依赖 CI，CD 依赖 CI+AB）→ passed。
4. dependencies_valid：隔离测试依赖安装、pytest -k stack、compileall、dev_sim compile/deploy/test/ab/cd
   命令参数与任务一致且可执行；每 5 分钟查询、不用脚本轮询/超长 sleep → passed。
5. policy_preserved：C-1/C-2/C-3/C-5/C-6 保留未放宽；C-4 按任务明确要求更新为完整 CI+AB+CD；
   新增 C-7 不构成放宽 → passed。

### 调度决定

任务明确要求「完成 CI、AB、CD」→ `ab_required=true`、`cd_required=true`。
