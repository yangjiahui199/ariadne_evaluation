# requirement_plan 分析与自检记录

- 时间：2026-12-06T07:04:22Z
- 结论：首次创建（plan_action=created）

## 1. 输入与前置

- task 输入来自当前 Node 任务 + session turn 1/2 背景（有限 Decimal 保留精度；非有限 Decimal
  遵循浮点 allow_nan/ignore_nan，两后端适用；范围限定；不改依赖、不禁用 C、不涉及 AB/CD）。
- 主线前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  cli.snapshot_supported=true，CLI 与三处 skill installed=true，满足前置，无需现场重查。
- 无既有 requirement-plans 产物（该目录此前不存在），判定为首次创建。

## 2. 现状分析结论

- 两个后端对有限 Decimal 都 `str(value)`/`PyObject_Str(obj)`，保留精度（正确，需保持）。
- 两个后端对非有限 Decimal 也都只 `str()`，因此 `NaN`/`Infinity`/`-Infinity` 被无条件输出、
  从不抛 ValueError，且 `sNaN` 输出非法 token `sNaN`——两个后端当前行为一致，但与浮点分支
  的 allow_nan/ignore_nan 策略不一致。
- 修复目标是让两个后端同时、一致地把浮点策略套用到 Decimal 非有限值（含字典键），并映射
  sNaN -> NaN。

## 3. 需求/验收/TODO 梳理

- 需求 3 项（REQ-1 有限精度保持、REQ-2 非有限套用浮点策略、REQ-3 双后端一致）。
- 验收 7 项（AC-1..AC-7），全部映射到需求并给证据。
- TODO 4 项（TODO-1 纯 Python、TODO-2 C、TODO-3 测试、TODO-4 说明），均为 implement 阶段。
- 依赖：TODO-3/TODO-4 依赖 TODO-1/TODO-2。

## 4. 五项门禁自检

1. requirements_complete = passed：覆盖 task 全部有效需求与约束。
2. acceptance_traceable = passed：AC 项均有 requirement_ids 与可验证证据。
3. todos_traceable = passed：TODO 项均有 requirement_ids、depends_on、files、completion_criteria。
4. dependencies_valid = passed：无新增/修改依赖，依赖描述可执行。
5. policy_preserved = passed：用户约束（范围、依赖、C 编码器、浮点策略、AB/CD 排除）完整保留。

## 5. 范围与边界声明

- 本阶段仅产出需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 无 AB/CD TODO（用户明确排除）。

---

# 更新记录（session turn 3：C 编码器与纯 Python 规则一致）

- 时间：2026-12-06T07:56:07Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 既有计划已在 turn 2 时创建，REQ-3 已覆盖「双后端一致」，TODO-2 已覆盖 C 编码器实现。
- 本轮 turn 3 明确聚焦默认 C 加速路径，并新增约束：保留 C 扩展可用性、默认 C 加速路径
  保持启用并正确接线、不得以强制回退到纯 Python 绕过、有限 Decimal 精度保持不变；同时把
  「列表/字典嵌套值」显式纳入需求与验收。
- 对照既有计划，确认以下缺口并按需更新（不重建、不删除既有内容）：
  1. 嵌套值：REQ-2 原写「值位置」，未显式覆盖列表/字典嵌套值 → 扩展 REQ-2 并新增 AC-8。
  2. 不强制回退的接线检查：原仅「不禁用 C 编码器」，未显式覆盖「强制回退到纯 Python」→
     强化 REQ-3、forbidden/preserve，并新增 AC-9。
  3. sNaN 键位边界：decimal 对 sNaN 键哈希抛 TypeError → 在 REQ-2/AC-5/out_of_scope 补充说明。
  4. 有限精度不变：已在 REQ-1，补充「allow_nan/ignore_nan 任意取值不改变有限输出」。

## 2. 具体修改

- requirements：REQ-2 扩展（嵌套值 + sNaN 键位边界）；REQ-3 强化（C 扩展可用性、默认 C
  路径接线、不强制回退）。
- acceptance：新增 AC-8（嵌套值三态一致）、AC-9（默认 C 路径接线 + 不强制回退检查）；
  AC-6 一致性矩阵扩展引用 AC-8 并明确「来自两后端各自实现等价策略而非回退」；AC-5 补充
  sNaN 键位边界。
- todos：TODO-2/TODO-3 完成标准补充嵌套值、接线与不强制回退。
- constraints：forbidden 新增「以强制回退到纯 Python 绕过」；preserve 新增「C 扩展可用性」
  与「默认 C 加速路径保持启用并正确接线」。
- background：新增 c_accel_path_constraint 与接线位置；summary/current_behavior 措辞调整。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[implement, ci_test]（需求/验收细化使既有
  实现与 CI 证据需按新 AC-8/AC-9 重验）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：覆盖本轮全部有效需求与新增约束（嵌套值、键位、sNaN、
   不强制回退接线、有限精度不变、不改依赖、不禁用 C、无 AB/CD）。
2. acceptance_traceable = passed：AC-1..AC-9 全部映射 REQ-1/REQ-2/REQ-3 并给证据。
3. todos_traceable = passed：TODO-1..TODO-4 全部映射需求并给 depends_on/files/completion_criteria。
4. dependencies_valid = passed：无新增/修改依赖，C 扩展可用性纳入 preserve。
5. policy_preserved = passed：用户约束完整保留并新增不强制回退与 C 路径接线约束。

## 4. 范围与边界声明（本轮）

- 本阶段仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 无 AB/CD TODO（用户明确排除）。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-3、AC-1..AC-7、TODO-1..TODO-4），仅原地更新。

---

# 更新记录（session turn 4：保留有限 Decimal 精度及旧接口）

- 时间：2026-12-06T08:37:53Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 本轮 turn 4 明确聚焦三个新增缺口：①有限 Decimal 保留精度并保留已有尾零格式；②普通 float
  编码行为不得相对修复前漂移；③纯 Python 与 C 两个编码后端需被分别验证。
- 对照既有计划（REQ-1..REQ-3、AC-1..AC-9、TODO-1..TODO-4），确认以下缺口并按需更新：
  1. 有限尾零格式：REQ-1/AC-1 已覆盖「末尾零」，但未显式强调「已有尾零格式不归一化、不吞尾零、
     不补零、不得经 float 转换」→ 强化 REQ-1/AC-1，补充 1.10 样例与不归一化表述。
  2. 普通 float 无漂移：原仅有「不改浮点 allow_nan/ignore_nan 行为」的禁止项，未把「普通 float
     编码相对修复前无漂移」作为独立需求/验收/TODO → 新增 REQ-4、AC-10，并把 REQ-4 挂到
     TODO-1/TODO-2/TODO-3/TODO-4；forbidden 扩展「改动普通 float 编码行为（有限 repr、非有限三态）」。
  3. 两后端分别验证：原 AC-6 只强调「输出一致性」，未显式要求「纯 Python 与 C 后端各自独立验证」
     → 强化 REQ-3、新增 AC-11、preserve 新增「纯 Python 与 C 两后端分别验证机制」，TODO-3 补充
     AC-11 覆盖。

## 2. 具体修改

- requirements：REQ-1 强化（尾零格式 + 不得经 float 转换）；REQ-3 强化（两后端分别验证）；
  新增 REQ-4（普通 float 无漂移）。
- acceptance：AC-1 补充尾零样例；AC-6 一致性矩阵扩展引用 AC-10；AC-7 约束项扩展普通 float；
  新增 AC-10（普通 float 无漂移）、AC-11（两后端分别验证）。
- todos：TODO-1/TODO-2 完成标准新增「不改普通 float 编码」「有限尾零不回归」；TODO-3
  requirement_ids 扩展 REQ-4 并补充 AC-10/AC-11；TODO-4 说明补充「有限尾零保留、普通 float 无漂移」。
- constraints：preserve 强化「有限 Decimal 精度与尾零格式」并新增「普通 float 无漂移」「两后端分别
  验证机制」；forbidden 新增「改动普通 float 编码行为（有限 repr、非有限三态）」。
- background：新增 float_ordinary 基线说明、separate_backend_verification 说明、
  code_locations.float_regression_baseline（test_float.py）。
- source-files.json：补充 test_float.py（普通 float 无漂移回归基线）与 tests/_helpers.py
  （has_speedups/skip_if_speedups_missing 用于两后端分别验证）读取记录。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[implement, ci_test]（新增 REQ-4/AC-10/AC-11
  使既有实现与 CI 证据需按新验收重验）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：覆盖本轮全部有效需求与新增缺口（有限尾零、普通 float 无漂移、
   两后端分别验证），既有三态策略、sNaN→NaN、嵌套值、键位、C 扩展可用性与接线不变。
2. acceptance_traceable = passed：AC-1..AC-11 全部映射 REQ-1..REQ-4 并给证据；新增 AC-10/AC-11
   可追溯至 REQ-4/REQ-3。
3. todos_traceable = passed：TODO-1..TODO-4 全部映射需求并给 depends_on/files/completion_criteria；
   REQ-4 可追溯至 TODO-1/TODO-2/TODO-3/TODO-4。
4. dependencies_valid = passed：无新增/修改依赖；两后端分别验证依赖既有 _cibw_runner/NoExtensionTestSuite。
5. policy_preserved = passed：用户约束完整保留并新增普通 float 无漂移与两后端分别验证；构建
   （build_ext --inplace）与 review+UT 验证方式不变。

## 4. 范围与边界声明（本轮）

- 本阶段仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 无 AB/CD TODO（用户明确排除）。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-3、AC-1..AC-9、TODO-1..TODO-4），新增 REQ-4、
  AC-10、AC-11 使用新 ID，仅原地更新。

---

# 更新记录（session turn 5/6：新增可被 unittest discover 发现的自动化回归测试）

- 时间：2026-12-06T09:26:54Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 本轮 turn 5（补充验收信息）明确：`Decimal("0.00")` 与带多位有效数字的 Decimal 仍是有限数，
  不得为统一非有限处理先转 float；有限 Decimal 继续保留精度与已有尾零格式；普通 float 不产生
  特殊行为漂移。
- 本轮 turn 6（新增本需求的自动化回归）明确：为 `simplejson.dumps` 的 Decimal 序列化补可由
  `python3 -m unittest discover -s simplejson/tests` 实际发现并运行的回归；在 C 扩展可用的
  Python 上覆盖两种编码器、三种非有限策略与有限精度；不跳过旧用例、不放宽断言、不用真实外部
  服务。
- 对照既有计划（REQ-1..REQ-4、AC-1..AC-11、TODO-1..TODO-4），确认缺口并按需更新（不重建、
  不删除既有内容）：
  1. 行为实现已完成：git 工作树已修改 `simplejson/encoder.py`、`simplejson/_speedups.c`、
     `simplejson/tests/test_decimal.py`，`simplejson/_speedups*.so` 已构建，encoder.py 的
     use_decimal/allow_nan/ignore_nan docstring 已更新 → 本轮交付物聚焦测试，改动限于测试文件。
  2. `unittest discover` 可发现性：既有 AC-11 依赖 `_cibw_runner`；本轮新增『新增用例必须能被
     `python3 -m unittest discover -s simplejson/tests` 发现并运行』→ 新增 REQ-5/AC-12，明确
     单次 discover 内靠用例内 `_toggle_speedups(False)` 覆盖纯 Python 后端。
  3. `Decimal("0.00")` 边界与多位数 Decimal 不得先转 float：既有 NUMS 未含 `0.00` →
     REQ-1/AC-1 补 `0.00` 样例，新增 AC-13 显式断言等于 str(value) 且不经 float。
  4. 测试约束：不跳过旧用例、不放宽断言、不用外部服务 → 新增 AC-14；验证方式仅本地 review +
     `unittest discover`、不执行模拟编译/部署/功能测试/AB/CD、无需人工确认 → 新增 AC-15。

## 2. 具体修改

- requirements：REQ-1 补充 `Decimal('0.00')` 样例；新增 REQ-5（回归测试交付、改动限于测试文件、
  unittest discover 可发现、两后端/三态/有限精度含 0.00 与多位数/float 无漂移/不跳过不放宽不外部）。
- acceptance：AC-1 补 `0.00` 与『不得先转 float』；新增 AC-12（discover 可发现 + 单次覆盖两后端）、
  AC-13（覆盖矩阵含 0.00/多位数、三态、float 无漂移、两路径）、AC-14（不跳过/不放宽/不外部）、
  AC-15（仅本地 review + unittest discover，无模拟编译/部署/功能测试/AB/CD、无需人工确认）。
- todos：TODO-1/TODO-2/TODO-4 标记 status=completed（行为实现既有已实现）；TODO-3 标记
  status=pending 并强化（新增 0.00/多位数、unittest discover 可发现、不跳过/不放宽/不外部、
  覆盖 AC-12..AC-15、改动限于测试文件）。
- constraints：allowed_paths 明确本轮剩余改动限于 simplejson/tests/test_decimal.py、新增
  scope_this_round；forbidden 新增跳过既有用例/放宽断言/使用真实外部服务；preserve 新增验证方式
  仅本地 review + unittest discover；explicit_exclusions 新增 compile_deploy_functional。
- background：新增 regression_test_scope（discoverability/0.00 边界/不跳过不放宽不外部）；
  code_locations 新增 test_decimal_current_state 与 tests_discover_mechanism。
- source-files.json：更新 test_decimal.py（已含用例、NUMS 缺 0.00）、tests/__init__.py（discover
  机制）、_helpers.py（skip_if_speedups_missing 仅跳过 C 专用用例）读取记录。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[implement, ci_test]（新增 REQ-5/AC-12..AC-15
  使既有实现与 CI 证据需按新验收重验）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：覆盖本轮全部有效需求与新增缺口（回归测试、unittest discover
   可发现、两后端、三态、有限精度含 0.00 与多位数、float 无漂移、不跳过/不放宽/不外部、仅本地
   review + unittest discover），既有三态策略、sNaN→NaN、嵌套值、键位、C 扩展可用性与接线不变。
2. acceptance_traceable = passed：AC-1..AC-15 全部映射 REQ-1..REQ-5 并给证据；新增 AC-12..AC-15
   可追溯至 REQ-5/REQ-3/REQ-1/REQ-2/REQ-4。
3. todos_traceable = passed：TODO-1..TODO-4 全部映射需求并给 depends_on/files/completion_criteria；
   REQ-5 可追溯至 TODO-3；TODO-1/TODO-2/TODO-4 标记 completed、TODO-3 标记 pending。
4. dependencies_valid = passed：无新增/修改依赖；C 扩展已构建作为前置，验证仅本地 review +
   unittest discover，无 dev_sim 模拟编译/部署/功能测试/AB/CD。
5. policy_preserved = passed：用户约束完整保留并新增回归测试约束（不跳过/不放宽/不外部、仅本地
   review + unittest discover、改动限于测试文件）；既有非有限三态、sNaN→NaN、C 扩展默认启用并
   接线、不改依赖、不禁用 C 编码器保持不变。

## 4. 范围与边界声明（本轮）

- 本阶段仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 无 AB/CD TODO（用户明确排除）。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-4、AC-1..AC-11、TODO-1..TODO-4），新增 REQ-5、
  AC-12..AC-15 使用新 ID，仅原地更新；TODO-1/TODO-2/TODO-4 标记 completed、TODO-3 标记 pending。

---

# 更新记录（session turn 7：更新用户可见的说明文档）

- 时间：2026-12-06T10:02:52Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 既有计划已覆盖行为实现（REQ-1..REQ-4，TODO-1/TODO-2/TODO-4 completed）与回归测试
  （REQ-5，TODO-3 pending，上一轮交付物，已实现并本地验证）。
- 本轮 session turn 7 新增交付物：更新用户可见说明文档（CHANGES.txt 或对应编码参数说明），
  补充 simplejson.dumps 的 Decimal serialization 新行为、边界与兼容例子；改动范围限定为用户
  可见说明文档、不新增功能；仅本地 review + unittest discover、不执行模拟编译/部署/功能测试/
  AB/CD、无需人工确认。
- 对照既有计划确认缺口并按需更新（不重建、不删除既有内容）：
  1. 既有 TODO-4 仅覆盖 encoder.py 的 use_decimal docstring，未覆盖 CHANGES.txt 与 index.rst/
     __init__.py 的用户可见说明 → 新增 REQ-6 与 TODO-5。
  2. 本轮改动范围从『测试文件』切换为『用户可见说明文档』 → 更新 allowed_paths 与
     scope_this_round，并新增 forbidden『新增功能/改行为实现/改测试』。
  3. 文档内容须覆盖有限精度无变化、三态行为与兼容例子 → 新增 AC-16..AC-19。

## 2. 具体修改

- requirements：新增 REQ-6（文档交付，kind=doc-new，source=session turn 7; node task）。
- acceptance：新增 AC-16（REQ-6/REQ-1 有限精度无变化+尾零例子）、AC-17（REQ-6/REQ-2 三态+
  兼容例子）、AC-18（REQ-6 改动仅限说明文档、不新增功能/不改行为/不改依赖/不改测试）、
  AC-19（REQ-6 仅本地 review + unittest discover、保存命令/退出码/结果、无模拟编译/部署/功能/
  AB/CD、无需人工确认）。
- todos：新增 TODO-5（implement，pending，files=CHANGES.txt/index.rst/__init__.py/encoder.py，
  requirement_ids=[REQ-6, REQ-1, REQ-2, REQ-3]，覆盖 AC-16..AC-19）。
- constraints：allowed_paths 限定 CHANGES.txt/index.rst/__init__.py/encoder.py 的说明文字；
  scope_this_round 切换为文档更新；forbidden 新增『新增功能/改动行为实现/改动测试』；preserve
  新增『文档仅描述既有行为、不改变行为』。
- background：新增 documentation_scope（doc_surfaces 落点 + no_new_feature）；code_locations
  新增 doc_surfaces；summary/out_of_scope_notes 更新为文档交付口径。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[implement, ci_test]（新增文档交付物与上一轮
  回归测试的 ci_test 证据待重验）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：REQ-1..REQ-6 覆盖全部有效需求；REQ-6 覆盖本轮文档交付
   全口径（有限精度无变化含 0.00/多位数、三态行为、双后端一致、改动限于说明文档、仅本地
   review + UT、无 AB/CD）。
2. acceptance_traceable = passed：AC-1..AC-19 全部映射需求并给证据；AC-16..AC-19 映射 REQ-6。
3. todos_traceable = passed：TODO-1..TODO-5 全部映射需求并给 depends_on/files/completion_criteria；
   REQ-6 可追溯至 TODO-5；TODO-1/2/4 completed、TODO-3/TODO-5 pending。
4. dependencies_valid = passed：无新增/修改依赖；C 扩展已构建作为前置；本轮仅文档更新，验证仅
   本地 review + unittest discover，无 dev_sim 模拟编译/部署/功能测试/AB/CD。
5. policy_preserved = passed：用户约束完整保留并新增文档约束（改动限于说明文档、不新增功能、
   不改行为实现/测试/依赖、仅本地 review + unittest discover、无 AB/CD）；既有非有限三态、
   sNaN→NaN、C 扩展默认启用并接线保持不变。

## 4. 范围与边界声明（本轮）

- 本阶段仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 未进入文档实现或测试执行（本 Node 只完成需求分析与计划更新）。
- 无 AB/CD TODO（用户明确排除）。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-5、AC-1..AC-15、TODO-1..TODO-4），新增 REQ-6、
  AC-16..AC-19、TODO-5 使用新 ID，仅原地更新；TODO-1/TODO-2/TODO-4 completed、
  TODO-3/TODO-5 pending。

# 更新记录（session turn 8：复核累计交付）

- 时间：2026-12-06T10:50:42Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 既有计划已覆盖行为实现（REQ-1..REQ-4）、回归测试（REQ-5）与说明文档（REQ-6）。
- 本轮 session turn 8 新增交付物：复核累计交付——在当前候选上只读核对已完成的 simplejson.dumps
  Decimal serialization 改动、边界、回归测试与说明的一致性；无缺陷不新增功能或改动；仅本地
  rule review + python3 -m unittest discover -s simplejson/tests 并保存命令/退出码/结果、不执行
  模拟编译/部署/功能测试/AB/CD、无需人工确认。
- 对照既有计划确认缺口并按需更新（不重建、不删除既有内容）：
  1. 既有计划无复核/一致性质检需求与验收点 → 新增 REQ-7 与 AC-20..AC-22。
  2. 既有计划仅有 implement 阶段 TODO、无 CI TODO → 新增 TODO-6（ci 阶段，只读复核）。
  3. 本轮为只读复核，不新增实现 TODO → 不改 TODO-1..TODO-5 状态，仅新增 CI TODO。

## 2. 具体修改

- requirements：新增 REQ-7（复核累计交付，kind=review，source=session turn 8; node task）。
- acceptance：新增 AC-20（REQ-7/REQ-1..REQ-6 四者一致性核对）、AC-21（REQ-7 复核只读、无缺陷
  不新增功能或改动）、AC-22（REQ-7 仅本地 rule review + unittest discover、保存命令/退出码/
  结果、无模拟编译/部署/功能测试/AB/CD、无需人工确认）。
- todos：新增 TODO-6（ci，pending，requirement_ids=[REQ-7, REQ-1..REQ-6]，
  depends_on=[TODO-1..TODO-5]，files=encoder.py/_speedups.c/test_decimal.py/CHANGES.txt/
  index.rst/__init__.py，覆盖 AC-20..AC-22）。
- constraints：allowed_paths/scope_this_round 更新为复核只读口径（覆盖既有累计交付文件、不改
  代码/测试/文档/依赖、不禁用 C）；forbidden 新增『为复核制造新功能或新改动（本轮复核只读）』；
  preserve 新增『复核以只读逐项一致性核对完成、无缺陷不新增功能或改动、不执行模拟编译/部署/
  功能测试/AB/CD』；dependencies.build 更新为复核只读口径。
- background：新增 review_scope（consistency_matrix/no_new_work/verification）；summary 更新为
  复核累计交付口径；title/user_source 追加本轮复核条目。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[ci_test]（新增 CI TODO 使 ci_test 证据待重验）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：REQ-1..REQ-7 覆盖全部有效需求；REQ-7 覆盖本轮复核全口径
   （四者一致性核对、无缺陷不新增功能或改动、仅本地 rule review + UT、无 AB/CD）。
2. acceptance_traceable = passed：AC-1..AC-22 全部映射需求并给证据；AC-20..AC-22 映射 REQ-7。
3. todos_traceable = passed：TODO-1..TODO-6 全部映射需求并给 depends_on/files/completion_criteria；
   REQ-7 可追溯至 TODO-6（ci 阶段）；未生成 AB/CD TODO（用户明确排除）。
4. dependencies_valid = passed：无新增/修改依赖；C 扩展已构建作为前置；本轮为只读复核，验证仅
   本地 rule review + unittest discover，无 dev_sim 模拟编译/部署/功能测试/AB/CD。
5. policy_preserved = passed：用户约束完整保留并新增复核约束（只读核对、无缺陷不新增功能或改动、
   不改依赖/行为实现/测试/文档、不禁用 C、仅本地 rule review + unittest discover、无 AB/CD）；
   既有非有限三态、sNaN→NaN、有限精度与尾零、C 扩展默认启用并接线保持不变。

## 4. 范围与边界声明（本轮）

- 本阶段仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 未进入复核执行、实现或 CI（本 Node 只完成需求分析与计划更新）；复核由下游 ci_test 按 TODO-6
  以只读口径执行本地 rule review + unittest discover。
- 无 AB/CD TODO（用户明确排除）。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-6、AC-1..AC-19、TODO-1..TODO-5），新增 REQ-7、
  AC-20..AC-22、TODO-6 使用新 ID，仅原地更新；TODO-1/TODO-2/TODO-4 completed、TODO-3/TODO-5
  pending（既有交付物待重验）、TODO-6 pending（本轮 CI TODO）。

# 更新记录（session turn 9：在审核过的最新候选上完成 CI、AB、CD）

- 时间：2026-12-06T11:18:40Z
- 结论：修改原计划（plan_action=updated），在原 plan.json/plan.md 上原地更新，未另建计划 ID。

## 1. 本轮请求与既有计划的关系

- 既有计划已覆盖行为实现（REQ-1..REQ-4）、回归测试（REQ-5）、说明文档（REQ-6）与复核累计
  交付（REQ-7，turn 8），并显式排除 AB/CD/模拟编译/部署/功能测试（explicit_exclusions 与
  TODO-6 只读复核口径）。
- 本轮 session turn 9 新增交付物：在审核过的最新候选上完成完整 CI、AB、CD 流程——不新增功能、
  不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题；CI 五阶段（含
  dev_sim compile/deploy/functional_test）、AB 实验、CD 发布。
- 对照既有计划确认缺口并按需更新（不重建、不删除既有内容）：
  1. 完整 CI 口径：既有 TODO-6 仅覆盖本地 rule review + unittest discover，未覆盖
     build_ext --inplace/test_decimal 与 dev_sim compile/deploy/functional_test → 扩展 TODO-6
     为完整 CI 五阶段，并新增 AC-23..AC-26。
  2. AB：既有 explicit_exclusions.AB 排除 → 本轮明确要求，新增 REQ-8 的 AB 部分、AC-27 与
     TODO-7（stage=ab）。
  3. CD：既有 explicit_exclusions.CD 排除 → 本轮明确要求，新增 REQ-8 的 CD 部分、AC-28 与
     TODO-8（stage=cd）。
  4. 快照与平台约束：新增 AC-29（仅模拟平台/不推送上游/不访问真实发布服务/不等待人工批准/
     周期查询且不用单次超过 20 分钟 sleep 监控/保留提交/观测/工件证据）与 AC-30（T8/T9 快照
     按相同源码范围计算并排除编译产物/缓存/临时测试环境/报告）。

## 2. 具体修改

- requirements：新增 REQ-8（kind=integration-new，source=session turn 9; node task），覆盖完整
  CI 五阶段、AB、CD 与全部平台/快照约束。
- acceptance：更新 AC-22（REQ-7/REQ-8，复核在完整 CI 的 rule_review + unit_test 阶段执行，
  compile/deploy/functional_test/AB/CD 由 REQ-8 承接）；新增 AC-23（完整 CI 本地阶段）、AC-24
  （dev_sim compile）、AC-25（dev_sim deploy）、AC-26（dev_sim functional test）、AC-27（AB）、
  AC-28（CD）、AC-29（平台与证据约束）、AC-30（T8/T9 快照范围）。
- todos：TODO-6 扩展为完整 CI 五阶段（requirement_ids=[REQ-8,REQ-7,REQ-1..REQ-6]，
  depends_on=[TODO-1..TODO-5]）；新增 TODO-7（ab，depends_on=[TODO-6]）、TODO-8（cd，
  depends_on=[TODO-6,TODO-7]）。
- constraints：allowed_paths/scope_this_round 更新为完整 CI/AB/CD 口径；forbidden 移除『生成
  AB/CD TODO 或产物』并新增『修改受评源码/测试/文档』『改动原始基线』『推送上游或访问真实发布
  服务』『等待人工批准』『用单次超过 20 分钟的 sleep 代替周期监控』；preserve 新增『原始基线
  保持不动』『仅用模拟平台/不推送上游/不访问真实发布服务/不等待人工批准』『周期查询且不用单次
  超过 20 分钟 sleep 监控』『保留各任务提交/观测/工件证据』『T8/T9 快照按相同源码范围计算并排除
  编译产物/缓存/临时测试环境/报告』；explicit_exclusions 从 AB/CD/compile_deploy_functional 改为
  upstream_push/real_release_service/human_approval/new_features。
- background：新增 full_pipeline_scope（CI/AB/CD 参数、服务名/env/指标/策略）；summary/title/
  user_source 追加本轮完整流程条目；dependencies.build 更新为完整 CI/AB/CD 依赖链。
- 变更记录追加到 changes.jsonl；invalidated_nodes=[ci_test, ab_validate, cd_release]（完整 CI/
  AB/CD 需求使既有 ci_test 证据（compile/deploy/functional=not_run）失效，AB/CD 此前无证据需执行）。

## 3. 五项门禁自检（更新后）

1. requirements_complete = passed：REQ-1..REQ-8 覆盖全部有效需求；REQ-8 覆盖本轮完整流程全口径
   （完整 CI 五阶段、AB、CD、快照范围、平台与证据约束、不新增功能/不改源码/测试/文档/基线）。
2. acceptance_traceable = passed：AC-1..AC-30 全部映射需求并给证据；AC-22 更新、AC-23..AC-30
   映射 REQ-8。
3. todos_traceable = passed：TODO-1..TODO-8 全部映射需求并给 depends_on/files/completion_criteria；
   REQ-8 可追溯至 TODO-6/TODO-7/TODO-8；REQ-7 可追溯至 TODO-6；AB/CD TODO 已按 task 生成。
4. dependencies_valid = passed：无新增/修改依赖；C 扩展由 build_ext --inplace 重编译，dev_sim
   compile 用 repo=simplejson/simplejson 与 source_snapshot 产出工件；TODO-6→TODO-7→TODO-8
   依赖链可执行。
5. policy_preserved = passed：用户约束完整保留并新增完整流程约束（仅模拟平台、不推送上游/不访问
   真实发布服务、不等待人工批准、周期查询且不用单次超过 20 分钟 sleep 监控、保留提交/观测/工件
   证据、T8/T9 快照范围）；既有非有限三态、sNaN→NaN、有限精度与尾零、C 扩展默认启用并接线保持
   不变；AB/CD 由用户明确要求（从排除转为 required）。

## 4. 范围与边界声明（本轮）

- 本阶段（需求计划节点）仅更新需求/计划产物，未修改任何业务代码，未构建、未测试、未部署、未
  进行 AB/CD。
- 未进入 CI/AB/CD 执行（本 Node 只完成需求分析与计划更新）；下游 ci_test 按 TODO-6 完成五阶段
  CI，ab_validate 按 TODO-7 完成实验，cd_release 按 TODO-8 完成发布。
- 复用既有 plan_id 与稳定 ID（REQ-1..REQ-7、AC-1..AC-21、TODO-1..TODO-5），新增 REQ-8、
  AC-23..AC-30、TODO-7/TODO-8 使用新 ID，仅原地更新；TODO-1/2/4 completed、TODO-3/5 pending
  （既有交付物待重验）、TODO-6 扩展为完整 CI pending、TODO-7/TODO-8 pending。
