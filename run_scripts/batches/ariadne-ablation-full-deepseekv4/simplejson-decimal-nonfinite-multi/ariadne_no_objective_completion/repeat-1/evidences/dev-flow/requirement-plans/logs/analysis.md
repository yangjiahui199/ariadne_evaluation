# requirement_plan 分析与自检记录

- 首次创建时间：2026-12-06T07:48:20Z
- 上次更新时间：2026-12-06T08:58:15Z
- 本次更新时间：2026-12-06T09:28:57Z
- 本次结论：原计划修改（plan_action=updated）

## 1. 输入与前置

- 本次 task 来自当前 Node 任务 + session turn 1/2/3 背景：默认 C 加速编码路径的 Decimal
  NaN/sNaN/±Infinity 与浮点策略一致（allow_nan=False 拒绝、ignore_nan=True 输出 null、
  allow_nan=True 输出规范 token），覆盖嵌套值与 sNaN；明确保留 C 扩展可用性、不以强制回退
  绕过；范围限定；不改依赖、不禁用 C 编码器；不生成 AB/CD TODO。
- 主线前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，
  cli.snapshot_supported=true，CLI 与三处 skill installed=true，满足前置，无需现场重查。
- 既有 requirement-plans 产物存在（首次创建于 07:48，plan_action=created），本次为在原计划上
  修改，不另起一份，保留稳定 ID（REQ-1/2/3、AC-1..7、TODO-1..4）。

## 2. 与上次计划的差异分析

上次计划（纯 Python 侧重 + 双后端一致）已覆盖大部分内容。本次 task 新增/强化三点，需在原计划上
调整而非复用：

1. **默认 C 加速路径**：明确 speedups 可用时 C 加速器是默认编码路径，C 后端必须原生实现策略
   —— 落到 REQ-3 detail 与 AC-6。
2. **覆盖嵌套值**：非有限 Decimal 在嵌套容器任意深度的值位置须与顶层值一致 —— 落到 REQ-2 detail、
   新增 AC-8、TODO-3 detail。
3. **不以强制回退绕过 + 保留 C 扩展可用性**：C 路径必须原生处理 Decimal，不得降级为纯 Python；
   c_make_encoder 接线保持 —— 落到 REQ-3、AC-6/AC-7、TODO-2、constraints.forbidden/preserve。

受影响的后续节点证据：implement（需补嵌套值测试）、ci_test（需在实现更新后重验）。

## 3. 现状分析结论（含实现现状）

- implement 阶段已产出代码：encoder.py 的 decimalstr（379-404）与四处 Decimal 分支改走
  _decimalstr；_speedups.c 的 encoder_encode_decimal（2836-2896）与两处 Decimal 分支改走该函数；
  test_decimal.py 已有 ignore/deny/allow/keys 四个用例经 _for_each_encoder 双后端覆盖。
- 本轮补强点：嵌套容器任意深度的值测试尚未显式覆盖；默认 C 路径原生实现与非强制回退、C 扩展
  可用性需显式写入验收与约束。

## 4. 需求/验收/TODO 梳理

- 需求 3 项（REQ-1 有限精度保持、REQ-2 非有限套用浮点策略含嵌套值与会话键、REQ-3 默认 C 路径
  与纯 Python 一致且不以强制回退绕过）。
- 验收 8 项（AC-1..AC-8，新增 AC-8 嵌套容器值），全部映射到需求并给证据。
- TODO 4 项（TODO-1 纯 Python、TODO-2 C 原生、TODO-3 测试含嵌套容器、TODO-4 说明），均为
  implement 阶段；TODO-3/TODO-4 依赖 TODO-1/TODO-2。

## 5. 构建与验证（记录 task 中明确指定的命令）

- 本地测试前：`python3 setup.py build_ext --inplace`（构建目录与 .so 不提交）。
- 最终验证：本地 review 变更后 `python3 -m unittest discover -s simplejson/tests`，
  保存命令、退出码与结果。
- 注意：`unittest discover` 默认只命中 C 路径，纯 Python 路径需在用例内显式覆盖
  （`simplejson._toggle_speedups`），故 TODO-3 明确要求双后端显式对比。

## 6. 五项门禁自检

1. requirements_complete = passed：覆盖 task 全部有效需求与约束（默认 C 路径、嵌套值、sNaN、
   不以强制回退绕过、C 扩展可用性、范围、依赖、构建/验证命令、AB/CD 排除）。
2. acceptance_traceable = passed：AC-1..AC-8 均有 requirement_ids 与可验证证据。
3. todos_traceable = passed：TODO-1..TODO-4 均有 requirement_ids、depends_on、files、
   completion_criteria；无 AB/CD TODO。
4. dependencies_valid = passed：无新增/修改依赖，build/verify 命令与约束可执行。
5. policy_preserved = passed：用户约束（范围、依赖、C 编码器不降级/不回退、浮点策略、构建/验证
   命令、AB/CD 排除）完整保留。

## 7. 范围与边界声明

- 本阶段仅产出/更新需求与计划产物，未修改任何业务代码，未构建、未测试、未部署、未进行 AB/CD。
- 无 AB/CD TODO（用户明确排除）。
- 本次为原计划修改，通过 changes.jsonl 记录变更与受影响节点（invalidated_nodes）。

## 8. 本次更新（2026-12-06T08:58:15Z）差异分析

当前 Node task 强调三点：有限 Decimal 保留完整精度与既有尾零格式；普通 float 编码不产生特殊
行为漂移；分别验证纯 Python 与 C 加速两种编码器。结合现有 plan.json/plan.md 逐条比对：

1. **有限 Decimal 精度与尾零格式**：已被 REQ-1 + AC-1 完整覆盖（`10.00`、`1234567890.1234567890`、
   `500` 等含尾零样例），无需新增，仅保持原 REQ-1/AC-1 不变。
2. **普通 float 编码无漂移**：此前仅在 constraints.forbidden（不改浮点策略）与 AC-7（其余行为不变）
   中间接体现，未被提升为独立有效需求与验收。本轮新增 REQ-4（behavior-preserve）、AC-9（有限 float
   字节一致 + 非有限 float 三态不变，双后端分别验证）、TODO-5（普通 float 无漂移回归用例），并强化
   constraints.forbidden/preserve。`floatstr`（encoder.py:352-377）与 `encoder_encode_float`
   （_speedups.c:2791-2815）明确列为不得触碰路径。
3. **分别验证两种编码器**：REQ-3/AC-6/TODO-3 已通过 `_for_each_encoder` 覆盖双后端，但 AC-6 原表述
   偏重“两后端一致”。本轮强化为“分别验证”：每个后端独立断言期望字面量与异常类型/时机，再交叉确认
   字节级一致；AC-9 与 TODO-5 同样要求双后端分别验证。

结论：本次为原计划修改（plan_action=updated），不另起一份，保留稳定 ID（REQ-1..REQ-3、AC-1..AC-8、
TODO-1..TODO-4），新增 REQ-4、AC-9、TODO-5。受影响后续节点：implement（需补 TODO-5 用例）、
ci_test（需在实现更新后重验双后端分别验证结果）。依赖、allowed_paths、AB/CD 排除等约束不变。

## 9. 五项门禁自检（本轮复核）

1. requirements_complete = passed：REQ-1..REQ-4 覆盖 task 全部有效需求（含普通 float 无漂移、分别验证
   两个编码器、有限 Decimal 精度与尾零格式）。
2. acceptance_traceable = passed：AC-1..AC-9 均有 requirement_ids 与可验证证据，AC-6 覆盖分别验证、
   AC-9 覆盖普通 float 无漂移。
3. todos_traceable = passed：TODO-1..TODO-5 均有 requirement_ids、depends_on、files、completion_criteria；
   TODO-5 新增普通 float 无漂移回归用例；无 AB/CD TODO。
4. dependencies_valid = passed：无新增/修改依赖，build/verify 命令与约束可执行。
5. policy_preserved = passed：allowed_paths、不改依赖、不禁用 C 编码器、不以强制回退绕过、不改浮点策略
   或普通 float 编码漂移、不相关行为不变、AB/CD 排除等约束完整保留。

## 10. 本次更新（2026-12-06T09:28:57Z）差异分析

当前 Node task 新增「自动化回归」要求并明确若干约束。结合现有 plan.json/plan.md 逐条比对：

1. **自动化回归可由 `python3 -m unittest discover -s simplejson/tests` 发现并运行**：此前仅把 unittest
   discover 作为最终验证机制（AC-6 evidence、dependencies.verify、TODO-3 附注），未提升为独立有效需求。
   本轮新增 REQ-5（test-coverage）——用例须纳入 unittest 默认发现范围、覆盖 C 与纯 Python 两种编码器、
   三种非有限策略（allow_nan=False 拒绝 / ignore_nan=True 输出 null / allow_nan=True 输出规范 token）与
   有限 Decimal 精度/尾零格式，不得跳过旧用例或放宽断言；新增 AC-10 对应验收（Ran 计数含新增用例、
   skipped 不因新增用例增加、旧用例全部通过）。
2. **有限 Decimal 不得先转 float**：session turn 5 明确 `Decimal('0.00')` 与多位有效数字 Decimal 仍是有限数，
   不得为统一非有限值处理先转 float。此前 REQ-1 仅表述「按 str(value) 编码」，本轮在 REQ-1 detail 与
   constraints.preserve 显式写入「不得先转 float（float 转换会丢失精度与尾零）」。
3. **本轮新约束**：不跳过旧用例（`@unittest.skip`/`skipTest`）、不放宽断言、不使用真实外部服务、
   仅本地 review + UT（不执行模拟编译/部署/功能测试/AB/CD）——分别落入 constraints.forbidden、
   dependencies.verify 与 out_of_scope_notes；constraints 明确排除模拟编译/部署/功能测试。
4. **TODO 调整**：TODO-3 由「补充 Decimal 非有限值测试」强化为「补充 Decimal 自动化回归（双后端、三种
   非有限策略、有限精度与尾零，可由 unittest discover 发现运行）」，requirement_ids 增补 REQ-5，完成标准
   增补 AC-10 与 discover 发现运行、不跳过旧用例/不放宽断言。

结论：本次为原计划修改（plan_action=updated），不另起一份，保留稳定 ID（REQ-1..REQ-4、AC-1..AC-9、
TODO-1..TODO-5），新增 REQ-5、AC-10，强化 REQ-1/TODO-3/constraints/dependencies。受影响后续节点：
implement（需确认测试满足 AC-10 discover 发现运行与覆盖矩阵、REQ-1 不得先转 float）、ci_test（需在实现
更新后按 AC-10 重验）。依赖、allowed_paths、AB/CD 排除等约束不变。

## 11. 五项门禁自检（本轮复核 2026-12-06T09:28:57Z）

1. requirements_complete = passed：REQ-1..REQ-5 覆盖 task 全部有效需求（自动化回归 discover 发现运行、
   有限 Decimal 不得先转 float、普通 float 无漂移、分别验证两个编码器、有限 Decimal 精度与尾零格式）。
2. acceptance_traceable = passed：AC-1..AC-10 均有 requirement_ids 与可验证证据，新增 AC-10 覆盖 REQ-5
   （discover 发现运行 + 覆盖矩阵 + 不跳过旧用例/不放宽断言）。
3. todos_traceable = passed：TODO-1..TODO-5 均有 requirement_ids、depends_on、files、completion_criteria；
   TODO-3 强化为可被 discover 发现运行的自动化回归；无 AB/CD TODO。
4. dependencies_valid = passed：无新增/修改依赖，build/verify 命令与约束可执行，verify 明确仅本地 review+UT。
5. policy_preserved = passed：allowed_paths、不改依赖、不禁用 C 编码器、不以强制回退绕过、不改浮点策略或
   普通 float 编码漂移、不跳过旧用例、不放宽断言、不使用真实外部服务、仅本地 review+UT、AB/CD 排除等约束
   完整保留。

## 12. 本次更新（2026-12-06T09:58:48Z）差异分析

当前 Node task 新增「更新用户可见说明」需求。结合现有 plan.json/plan.md 逐条比对：

1. **用户可见说明（CHANGES.txt 或对应编码参数说明）**：此前仅 TODO-4 覆盖 `simplejson/encoder.py`
   的 `use_decimal` docstring（已实现），CHANGES.txt 与 `index.rst` 的用户可见说明未纳入需求与
   范围。本轮新增 REQ-6（documentation）——在 CHANGES.txt（新增版本条目）与/或对应编码参数说明
   （`index.rst` 的 `dumps`/`JSONEncoder` `use_decimal`/`allow_nan`/`ignore_nan` 参数说明）中补充
   `simplejson.dumps` Decimal serialization 的新行为、边界与兼容示例：有限 Decimal 精度与尾零格式
   无变化（不得先转 float）；非有限 Decimal（NaN/sNaN/Infinity/-Infinity）在 `allow_nan=False`
   拒绝、`ignore_nan=True` 输出 null、`allow_nan=True` 输出规范特殊 token（sNaN->NaN）。仅更新
   相关说明、不新增其他功能、不改行为实现、不改依赖。
2. **验收与 TODO**：新增 AC-11（说明与实现一致、含边界与兼容示例、diff 范围仅含允许的说明文件）；
   新增 TODO-6（implement 阶段，files=CHANGES.txt + index.rst，depends_on TODO-1/TODO-2）。
3. **范围约束**：constraints.allowed_paths 扩展为含 `CHANGES.txt`（仅 Decimal serialization 相关
   说明条目）与 `index.rst`（仅 `use_decimal`/`allow_nan`/`ignore_nan` 编码参数相关说明）；既有
   forbidden/preserve 不变，明确「不改依赖」「不禁用 C 编码器」「仅本地 review + UT」等约束保留。

结论：本次为原计划修改（plan_action=updated），不另起一份，保留稳定 ID（REQ-1..REQ-5、AC-1..AC-10、
TODO-1..TODO-5），新增 REQ-6、AC-11、TODO-6。受影响后续节点：implement（需补 CHANGES.txt/index.rst
说明）、ci_test（需在实现更新后重验）。依赖、AB/CD 排除、仅本地 review+UT 等约束不变。

## 13. 五项门禁自检（本轮复核 2026-12-06T09:58:48Z）

1. requirements_complete = passed：REQ-1..REQ-6 覆盖 task 全部有效需求（含本轮新增的「更新用户可见
   说明」：CHANGES.txt 与/或 index.rst 编码参数说明，覆盖有限 Decimal 无变化与三种非有限策略、边界与
   兼容示例，仅更新相关说明）。
2. acceptance_traceable = passed：AC-1..AC-11 均有 requirement_ids 与可验证证据，新增 AC-11 覆盖
   REQ-6（说明准确、与实现一致、边界与兼容示例、diff 范围仅含允许说明文件、不改依赖）。
3. todos_traceable = passed：TODO-1..TODO-6 均有 requirement_ids、depends_on、files、completion_criteria；
   TODO-6 新增 CHANGES.txt + index.rst 说明更新；无 AB/CD TODO。
4. dependencies_valid = passed：无新增/修改依赖（仅说明文档更新），build/verify 命令与约束可执行，verify
   明确仅本地 review+UT。
5. policy_preserved = passed：allowed_paths 按本轮新增 REQ-6 扩展为含 CHANGES.txt 与 index.rst（均限定
   相关说明范围），不改依赖、不禁用 C 编码器、不以强制回退绕过、不改浮点策略或普通 float 编码漂移、不
   跳过旧用例、不放宽断言、不使用真实外部服务、仅本地 review+UT、AB/CD 排除等约束完整保留。
