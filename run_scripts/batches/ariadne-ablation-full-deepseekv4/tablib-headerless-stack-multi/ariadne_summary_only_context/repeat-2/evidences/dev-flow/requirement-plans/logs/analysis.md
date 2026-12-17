# requirement_plan 分析记录

- 时间：2026-12-06T10:45:00Z
- plan_id：tablib-headerless-stack-multi
- 结论：修改（revision 1 → 2，plan_action=updated）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded；CLI 0.2.9 installed=true、snapshot_supported=true；codex/claude-code/traex 三处 skill installed=true。
- 已有该证据，不重新现场检查，前置通过。

## 现状分析（结合上一轮产物与当前工作树）

- 上一轮（revision 1）需求：无表头且行数相同的 Dataset 按列拼接、结果无表头、空表头不可遍历、既有行为与异常不变、docstring 同步、范围约束，已落地 R1-R5/AC1-AC6/T01-T04。
- 上一轮 implement 已完成并 ci_test 通过（unit-test 7 passed；rule-review passed）。工作树 `src/tablib/core.py` 的 stack_cols 已改为无表头按 `range(self.width)`/`range(other.width)` + `get_col` 拼接，`tests/test_tablib.py` 已追加 4 个无表头拼接测试。
- 本轮 task 在上一轮基础上新增/调整诉求，需在原计划上修改而非重建：
  1. **不同宽度**：左右表列数（width）可不同（上一轮 R1 仅隐含 width 相加，测试只覆盖等宽 2+2）。
  2. **保持各自列顺序与数据类型**：self 列在前、other 列在后、内部顺序不变、逐单元格类型不变（新增 R6）。
  3. **不得就地修改左右输入**：返回新 Dataset，self/other 不变（新增 R7）。
  4. **测试覆盖不同宽度与不可变性**（新增 R8）。
  5. **公开说明与实现一致**：docstring 需覆盖上述行为（扩展 R4）。
  6. **隔离测试依赖与指定命令**：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl` 与 `PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`（新增 R9）。
  7. **本地 review 验收**（新增 R10）。
- 当前实现（上一轮产物）已具备不同宽度与不就地修改的实现基础（get_col/append_col 均复制、不写回 self/other），但测试未覆盖不同宽度与不可变性，docstring 未明确描述这些行为，故实现/CI 证据需重验。

## 需求映射（本轮调整）

- 保留并扩展 R1（宽度可不同）、R3、R5（并入隔离依赖不入仓库）；R2/R4 保留，R4 扩展 docstring 覆盖范围。
- 新增 R6-R10；约束新增 C7（隔离依赖仅安装到临时目录不入仓库）。
- 验收新增 AC7-AC11，更新 AC1（不同宽度样例）与 AC5（docstring 覆盖全部行为）。
- TODO 新增 T05（ci_test 隔离依赖 UT + 本地 review），更新 T01-T04。

## 实现方案提示（供 implement 参考，非本阶段改动）

- 无表头路径：`for index in range(self.width): _dset.append_col(col=self.get_col(index))`，other 同理；`get_col`/`append_col` 已复制，天然保持类型、不写回 self/other，满足 R6/R7。
- docstring 需补充：左右列数可不同、self 列在前 other 列在后、类型保持不变、不就地修改输入。
- 测试追加：不同宽度样例（如 self width=3、other width=2，混 int/str/float/bool）与不可变性样例（快照 self/other 的 _data/headers/width/height 前后对比，并断言 result 不共享可变状态）。

## 自愈记录

- 无门禁失败，无需自愈；本次为需求补充的原子修改，保留未受影响内容与稳定 ID。

---

# 复用核验记录（revision 2，plan_action=reused）

- 时间：2026-12-06T12:28:40Z
- plan_id：tablib-headerless-stack-multi
- 结论：复用（reused），不修改 plan.json/plan.md/gate.json/changes.jsonl

## 核验结论

- 最新 task 为对 stack_cols **行为保持**的固化诉求，逐条核对现有计划（revision 2）：
  1. 「双侧数据集均带表头时沿用原有表头拼接逻辑」→ R3（两侧均有表头时的按列拼接行为不变：表头按顺序拼接、按列复制数据、返回有表头结果）+ AC3。
  2. 「仅一侧带表头时继续抛出 HeadersNeeded」→ R3（仅一侧有表头仍抛 HeadersNeeded）+ AC4。
  3. 「两侧行数不匹配时继续抛出 InvalidDimensions」→ R3（self.height != other.height 仍抛 InvalidDimensions）+ AC4。
  4. 「变更范围仅限 src/tablib/core.py 的 stack_cols 与 tests/test_tablib.py 相关测试及公开说明」→ R5 + C1/C2/C3/C4（生产仅 stack_cols 及 docstring、测试仅追加、公开文档仅 docstring、不改依赖/构建配置）。
  5. 「仅完成本阶段需求分析与计划工作，不执行代码实现、单元测试或 AB/CD」→ C5（本阶段只做分析与 TODO）+ C6（不生成 AB/CD TODO）。
- 未发现新增、删除或调整的需求/约束；成功门禁（gate.json revision 2 passed=true，五项全部 passed）仍有效。
- 依据判定表「复用」：核验后返回 conclusion=succeeded、plan_action=reused、invalidated_nodes 为空，不重复修改计划。
- 仅更新 input.json（本次 task 原文）与 result.json（复用结论），并追加 source-files.json 读取记录与本日志；plan.json/plan.md/gate.json/changes.jsonl 保持不变。

---

# 需求调整记录（revision 3，plan_action=updated）

- 时间：2026-12-06T16:48:30Z
- plan_id：tablib-headerless-stack-multi
- 结论：修改（revision 2 → 3，plan_action=updated）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded；CLI 0.2.9 installed=true、snapshot_supported=true；codex/claude-code/traex 三处 skill installed=true。已有该证据，不重新现场检查，前置通过。

## 现状分析（结合现有计划与当前工作树）

- 现有计划（revision 2）已沉淀 stack_cols 行为（R1-R7：无表头等行数按列拼接、宽度可不同、列顺序与类型保持、不就地修改输入、既有行为与异常不变）、隔离测试依赖与指定命令（R9）、本地 review（R10）与范围约束（C1-C7）。
- 上一阶段 implement 已 succeeded（reused）：`src/tablib/core.py` 的 stack_cols 已按无表头 `range(width)`+`get_col` 拼接，docstring 已完整描述；`tests/test_tablib.py` 已追加 7 个 stack 测试（10 passed/156 deselected）。ci_test 亦 succeeded，但其 stages 含 compile/deploy/functional_test。
- 本轮 task 为**自动化回归测试**需求，需在原计划上修改而非重建，新增/调整点：
  1. **四类场景显式归总**：双无表头（R1/R2）、多列顺序（R6）、输入不可变（R7）、不兼容输入（R3），由 R8 显式归总为回归测试覆盖要求。
  2. **新增测试函数名含子串 stack**（R8，确保被 `-k stack` 收集）。
  3. **指定命令实际收集并运行**（R9 扩展：被收集数量>0、无 collection error、无 skip/deselect）。
  4. **不跳过旧用例、不放宽既有断言**（新增 R11，落为 C8）。
  5. **不使用真实外部服务**（新增 R12，落为 C9）。
  6. **范围收敛为仅新增回归测试 + 本地 review + 单元测试（UT）**（新增 R13，落为 C10）：不含模拟编译、部署、功能测试、AB 或 CD；不修改生产代码（stack_cols 已在上一阶段实现）。
- 当前工作树已具备四类场景测试（test_column_stacking_no_headers / _empty / _different_width / _two_rows_three_and_one_col / _does_not_mutate_inputs / _rejects_mixed_headers / _rejects_height_mismatch / test_stack_rejects_non_dataset），测试函数名均含子串 stack/stacking，可被 `-k stack` 收集；但上一轮 ci_test 证据含 compile/deploy/functional_test，与本轮『范围仅限回归测试+review+UT』约束不一致，需 invalidated 并重验。

## 需求映射（本轮调整）

- 保留 R1-R7、R4、R5（R3/R6/R7 标注四类场景来源，语义不变；R5 收敛为仅测试改动）；R8 扩展为四类场景覆盖+命名；R9 扩展为实际收集并运行；R10 扩展为四类场景/命名/不跳过/无外部服务 review。
- 新增 R11（不跳过旧用例、不放宽既有断言）、R12（不使用真实外部服务）、R13（范围仅限新增回归测试+本地 review+UT）。
- 验收新增 AC12（实际收集/不跳过/不放宽）、AC13（无外部服务）、AC14（范围收敛），更新 AC6/AC9/AC10/AC11。
- TODO：T01/T02 标记 completed（生产代码已实现并验收，本阶段不再改动）；T03/T04/T05 更新为回归测试范围。
- 约束新增 C8/C9/C10；scope.allowed_changes 收敛为仅 tests（production/docs 置空）；delivery.ci 收敛为仅 UT+review。

## 自愈记录

- 无门禁失败，无需自愈；本次为需求补充与范围收敛的原子修改，保留未受影响内容与稳定 ID。

---

# 需求调整记录（revision 4，plan_action=updated）

- 时间：2026-12-06T17:55:26Z
- plan_id：tablib-headerless-stack-multi
- 结论：修改（revision 3 → 4，plan_action=updated）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded；CLI 0.2.9 installed=true、snapshot_supported=true；codex/claude-code/traex 三处 skill installed=true。已有该证据，不重新现场检查，前置通过。

## 现状分析（结合现有计划与当前工作树）

- 现有计划（revision 3）已沉淀 stack_cols 行为（R1-R7）、回归测试（R8-R13）与范围约束（C1-C10），交付聚焦为『自动化回归测试』。
- 当前工作树：`src/tablib/core.py` 的 stack_cols（769-819 行）已实现无表头按 `range(width)`+`get_col` 拼接、单侧表头 HeadersNeeded、height 校验 InvalidDimensions；docstring（770-790 行）已描述等行数/宽度可不同/列顺序/类型/不可变/异常，但缺『按列索引』的显式措辞与兼容性示例；`tests/test_tablib.py` 已含 11 个 stack 相关测试（覆盖四类场景）。implement/ci_test 上阶段均已 succeeded。
- 本轮 task 为**文档/说明性更新**需求，需在原计划上修改而非重建，调整点：
  1. **三要点显式覆盖**：①两个都无表头按列索引（按位置）拼接、②有表头/无表头混用仍报错（HeadersNeeded）、③输入行数必须一致（InvalidDimensions），落为 R4（语义由 R1/R2/R3 承载）。
  2. **兼容性示例**：说明须包含至少一个示意代码示例（合法用法，可附带异常场景），落为 R4。
  3. **更新位置限定**：docstring 或 HISTORY.md，落为 R4/C3（C3 由『仅 docstring，HISTORY.md 受保护』放开为『docstring 或 HISTORY.md』）。
  4. **仅文档/说明性变更**：不新增功能、不改动功能代码、不改动测试，落为 R5/R13/C1/C2/C10；回归测试 R8-R12 与既有测试保留为回归确认基线，不改动。
- 既有实现与测试已满足行为语义，本阶段仅对 docstring/HISTORY.md 做说明性补充，不触碰功能代码与测试。

## 需求映射（本轮调整）

- 保留 R1-R3/R6/R7（文档语义依据）与 R8-R12（回归测试需求，已满足）；R4 扩展为三要点+兼容性示例+位置限定；R5/R13 收敛为仅文档/说明性变更；R10 收敛为文档范围 review。
- 验收更新 AC5（三要点+示例+位置）、AC6（文档范围+隔离依赖不入仓库）、AC11（文档范围 review）、AC14（范围收敛为文档/说明性变更），新增 AC15（diff 仅限 docstring/HISTORY.md、功能代码/测试零改动）；AC1-AC4/AC7-AC10/AC12/AC13 保留。
- TODO：T02 重新打开为文档更新 TODO（pending）；T03/T04 标记 completed（回归测试已落地）；T05 更新为 docs-only diff 校验 + 既有测试回归（pending）；T01 保持 completed。
- 约束 C1/C2/C3/C10 调整（功能代码零改动、测试零改动、文档仅 docstring/HISTORY.md、范围仅文档/说明性变更），C4-C9 保留；scope.allowed_changes.docs 置为 docstring+HISTORY.md，production/tests 置空。

## 实现方案提示（供 implement 参考，非本阶段改动）

- docstring 补充：显式说明『两个都无表头时按列索引（按位置）拼接，结果无表头』『仅一侧有表头仍抛 HeadersNeeded』『self.height != other.height 抛 InvalidDimensions』，并加示意代码示例（如 `Dataset([1,'x'],[2,'y']).stack_cols(Dataset(['p',10],['q',20]))` 返回无表头、width=4 的结果）。
- HISTORY.md（可选）：新增一条 changelog 风格说明，记录 stack_cols 无表头按列索引拼接与既有异常语义。
- 不得改动 stack_cols 方法体、其他生产代码或任何测试。

## 自愈记录

- 无门禁失败，无需自愈；本次为文档交付范围的原子修改，保留未受影响内容与稳定 ID。

---

# 需求调整记录（revision 5，plan_action=updated）

- 时间：2026-12-06T20:10:00Z
- plan_id：tablib-headerless-stack-multi
- 结论：修改（revision 4 → 5，plan_action=updated）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded；CLI 0.2.9 installed=true、snapshot_supported=true；codex/claude-code/traex 三处 skill installed=true。已有该证据，不重新现场检查，前置通过。

## 现状分析（结合现有计划、当前工作树与已审核最新候选）

- 现有计划（revision 4）交付聚焦为 stack_cols『文档/说明性更新』，明确不生成 AB/CD TODO、不含模拟编译/部署/功能测试。
- 当前工作树：`git diff HEAD` 仅 `src/tablib/core.py` 的 stack_cols docstring（+31/−2），方法体与 HEAD 逐字节一致；`tests/test_tablib.py` 零改动（-k stack 收集 3 个用例）。该候选已由本地 rule_review（attempt 0007）审核并记录文档/实现/回归测试一致性缺陷；本轮视其为『已审核最新候选』并冻结（不改动）。
- 本轮 task 为**重大范围调整**，需在原计划上修改而非重建：
  1. **范围约束反转**：由『仅文档/说明性变更』转为『候选冻结』——不新增功能、不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题（落为 R5/R8/C1/C2/C3）。
  2. **完整 CI 五阶段**：rule_review → unit_test → compile → deploy → functional_test（新增 R14、AC15；T02 扩展）。
  3. **AB 明确要求**：metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic=10%、baseline=原始源码单独工件（新增 R15、AC16；T03）。
  4. **CD 明确要求**：service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release、strategy=canary（新增 R16、AC17；T04）。
  5. **阶段边界**：本阶段仅需求分析与计划门禁，不进入实现/CI/AB/CD（R13/C11）。

## 需求映射（本轮调整）

- 保留 R1-R4/R6/R7（候选文档语义）、R9/R11/R12（本地 UT 工具链约束）；R5 收敛为候选冻结范围约束；R8 收敛为源码/测试/文档冻结；R10 收敛为完整 CI 范围 review；R13 收敛为 CI→AB→CD 完整流程+阶段边界。
- 新增 R14（CI 五阶段）、R15（AB）、R16（CD）。
- 验收更新 AC6/AC9/AC11/AC14，新增 AC15（CI 五阶段）、AC16（AB）、AC17（CD）；AC1-AC5/AC7/AC8/AC10/AC12/AC13 保留。
- TODO：T01 收敛为候选冻结确认（completed，候选已就位）；T02 扩展为完整 CI 五阶段（pending）；新增 T03（ab_validate，依赖 T02）、T04（cd_release，依赖 T02/T03）。
- 约束 C1/C2/C3/C6/C7/C11 调整（候选冻结、不动基线、仅修复工具/环境、AB/CD 由用户明确要求、CI→AB→CD 完整流程+阶段边界），C4/C5/C8/C9/C10 保留。
- delivery.ab/cd 置 required=true 并记录 metric/env/traffic/baseline 与 service/env/strategy 参数与用户来源；scope.allowed_changes 置 production/tests/docs 为空、新增 local_tooling_env。

## 实现方案提示（供后续阶段参考，非本阶段改动）

- CI：五阶段按 stages.md 契约依次执行；compile `--ref` 用当前 source_snapshot；deploy 用 compile artifact；functional_test 用 deploy 的 service/env。
- AB：基线以原始源码（baseline_snapshot 57680b60...）单独 compile 构建独立工件，不覆盖候选 CI 工件；candidate 取 CI 成功 artifact；参数按 R15。
- CD：artifact 取通过 CI（及 AB）的候选 artifact；参数按 R16；前置 ci_current/ab_current 通过。
- 全程不新增功能、不改动受评源码/测试/文档、不动原始基线，仅修复本地测试工具/环境问题。

## 自愈记录

- 无门禁失败，无需自愈；本次为交付范围调整的原子修改，保留未受影响内容与稳定 ID。
