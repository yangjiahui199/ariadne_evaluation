# implement：业务代码实现

## 固定最小结果：必须写入，否则后续阶段不会执行

本节点的唯一执行结果文件是 `artifacts/dev-flow/implementations/result.json`。实际完成本阶段并核验通过后，必须在该文件写入最小 JSON：

```json
{"conclusion": "succeeded"}
```

只在最终回复里说完成、只打印 JSON 或只写其他文件都不算交付；固定文件缺失，或 `conclusion` 不是 `succeeded`，后续阶段不会执行。运行器在每次调用前置为 `running`；即使复用已有业务成果，也要核验后重新发布本轮结果。失败或前置缺失写相应 `conclusion`，可附 `reason`；正常平台等待不得提前标记成功。

`result.json` 只需这些最小字段。下文的门禁、快照、工件、任务 ID、报告引用及失效记录由 Agent 核验并保存在业务主产物和日志里，不是最小结果的必填字段；执行器不追查它们。上游业务信息直接读取各阶段固定目录里的主产物。

## 职责与输入

根据本次 task、需求分析阶段的现有产物、已有实现记录和真实代码，在当前业务工作区完成有效需求对应的实现 TODO。输入只有 task；不得要求用户填写 task_ref、plan_ref、prepared_ref 或 checkpoint_ref。

目标是落实上游产物里的当前有效需求及其实现 TODO，不能只根据 task 临时编一份实现计划，不能仅把 TODO 标为完成。CI/AB/CD TODO 属于后续 Node，不在本 Node 中标记为已完成。

## 前置与读取范围

主线前置：先确认完整安装成功产物（含 cli.snapshot_supported=true）、有效需求计划与所有更早必需阶段已通过；缺安装前置返回 prepare_required，需求/实现前置缺口按现有对应结论交给 Router。复用成功证据算通过，不能越过未通过阶段。

唯一上游目录是项目根目录下的 `artifacts/dev-flow/requirement-plans/`。本 Node 必须自行读取该目录，目录位置不来自用户 input。

该目录提供：

- 当前累计有效需求：已有需求以及后续 task 对其增加、修改、移除的结果。
- 验收点和功能边界：用于判断代码是否落实需求。
- TODO 及其依赖、完成条件和需求映射：确定本 Node 需要实现哪些项。
- 当前有效约束：允许修改的业务目录、禁止文件、实现限制等。
- 需求调整记录与门禁结果：识别最新有效计划和受影响项，避免使用已经作废的旧计划。

先读取固定 result.json 的前置状态，再直接读取同目录 plan.json 和相关调整记录。当前契约的主计划是 `plan.json`，结果入口是 `result.json`，门禁是 `gate.json`，调整记录是 `changes.jsonl`。这些文件名是当前存储约定，不能只检查单个文件是否存在就认定需求已落实。`input.json` 仅保存最近一次 task，可能只是增量调整；不能把它当作全部有效需求。

上游计划缺失、门禁未通过、缺少实现依据或本次 task 的需求调整尚未体现在计划中时，落诊断产物，固定 result.json 写 `conclusion=requirement_plan_required` 和可选 reason，业务门禁与诊断另存。不得伪造计划或在本 Node 改写需求与验收条件。若只是本 Node 读错路径、解析失败或其他可恢复操作错误，先自行修复，不把普通错误当作上游缺失。

## 执行与复用

唯一实现产物目录是 `artifacts/dev-flow/implementations/`，相对项目根目录。读取其中的实现主记录、结果、门禁、实际代码快照及调整记录，并检查真实业务代码。

结合 task、上游有效需求/实现 TODO、现有产物和代码判断：

1. 成功门禁有效，当前实现仍覆盖全部本阶段有效需求与实现 TODO，没有待处理变更：复用现有代码和实现记录，不重复编码。若本 Node 已被调度，可核实后输出 reused；Router 已确认可复用时应直接跳过本 Node。
2. 上游有新增、修改、移除或重新打开的实现 TODO：只调整受影响的现有代码，保留其他实现与完成记录，更新同一份实现主记录。
3. 已有部分实现或门禁失败：继续现有代码和记录，完成缺失项并自愈，不能另建完整实现替代它。
4. 当前 task 仅调整 UT 覆盖率、实验或发布设置，而代码实现仍满足需求：不制造新代码变更，后续验证阶段处理这些变化。

不以 task 字符串相等、历史 succeeded、TODO 标记完成或文件存在单独判断复用。必须能把有效需求/TODO 对应到真实代码。当前代码已不支持旧成功结论时，不能复用旧记录。

CI 自愈后的代码应结合最新可信 CI 修复证据判断；同一有效需求已落实时，不因较早的实现快照与 CI 修复后代码不同而反复进入实现/CI 循环。确有未满足实现 TODO 或无法核实代码仍满足需求时继续检查和修复。

源码位置根据 task 和上游计划定位，保持同一业务工作区。不得重置既有代码、重建仓库或另起完整实现。需求调整和代码修复都在原文件上进行，保留未受影响的内容。

更新 `artifacts/dev-flow/implementations/implementation.json` 中的需求/TODO→文件/变更映射、实现进度与当前代码快照。需要更新上游 TODO 进度时，只修改本阶段实现状态和实现证据；不要修改需求、验收点、约束，也不要标记 CI/AB/CD 完成。

实现进度应表示“已实现，待 CI 验证”。完整规则 review、UT/覆盖率、编译、部署和功能测试在 ci_test 执行；必要的局部诊断不等于全套 CI 通过。

读取 编排器提供的 `worktree_snapshot.md` 和已安装 dev-sim skill 的 `references/snapshot.md`，按共享口径调用 `dev_sim snapshot`。首次改业务文件前确定范围并保存原始 review 基线，不覆盖旧基线。接手时用当前源码 ID 对照同一有效需求的实现记录；代码修改后重算，把实际 `source_snapshot`、`snapshot_generated_at`、范围与原始响应写入 `source.json`，并让 `implementation.json` 记录已核验版本，核验完成后在 `result.json` 发布最小通过结果。交给 CI 的是实现证据，不是 CI 通过证明；CI 要单独找与当前快照匹配的成功记录。

## 成功门禁

1. `todos_implemented`：上游当前有效需求对应的所有本阶段实现 TODO 都有真实代码依据，要求的逻辑和边界已落实。只有状态标记不算完成。
2. `diff_valid`：代码变化符合目标，没有未处理冲突、占位实现或明显残缺，并有实际差异或已存在实现依据。已经满足需求时不要求新造非空 diff。
3. `scope_valid`：业务代码修改符合当前有效允许目录、禁止文件与其他实现约束。
4. `snapshot_recorded`：当前实际代码快照、需求/TODO 映射、检查结果与实现产物已保存并相互对应。

四项全部 passed、产物保存成功才返回 succeeded；这只表示实现阶段完成待 CI。

## 失败与自愈

任一可恢复文件操作、代码缺陷、TODO 缺漏、修改范围、差异、快照或输出格式检查失败，都执行：读取完整问题与日志 → 定位原因 → 修复现有代码或记录 → 重新检查。持续直到四项门禁通过。

不得因第一次失败、自定固定重试次数或“暂无安全修复”的主观判断就提前返回 failed。不要把可恢复检查失败作为 handler 执行失败交回，当前 Runtime 会直接结束该批次。不能通过放宽需求/约束、假标 TODO、伪造 diff/报告让门禁通过。同一次需求调整只应用一次，自愈不重复叠加相同功能。

上游计划确实需要补齐时使用 requirement_plan_required。只有明确取消、外部执行预算耗尽，或有具体证据且确实无法自动解除的阻塞时记录 failed 与原因；不得将普通检查失败解释为不可恢复。

## 产物与输出

```text
artifacts/dev-flow/implementations/
  input.json           # 本次 task
  implementation.json  # 同一实现主记录：需求/TODO→代码映射、实现进度和实际快照
  changes.diff         # 真实代码差异；复用时不强行制造新差异
  source.json          # 源码快照 ID、生成时间、范围与原始 CLI 响应
  gate.json            # 四项实现门禁及检查证据
  result.json          # 本 Node 的结构化 output，按 output.schema.json 校验
  changes.jsonl        # 追加需求驱动的代码调整记录
  logs/                # 检查、实现、诊断和自愈记录
  failure.json         # 上游前置缺失或最终无法继续的具体诊断
```

代码变更开始前使旧成功结果失效；记录实际前后代码状态及受影响 TODO。所有主产物在固定目录与同一路径更新，不建立另一个实现目录替代它。完成检查和产物保存后，最后原子发布成功 result.json。

固定 result.json 只需按 output.schema.json 写 conclusion。implementation_action、输入和计划信息、source_snapshot、snapshot_generated_at、门禁、证据与 invalidated_nodes 保存到 implementation.json 和日志。

- 首次完成实现用 implemented。
- 修改现有实现用 updated，并给出 changes_ref。
- 复用已满足需求的代码用 reused，invalidated_nodes 必须为空。

代码变化后，根据实际影响记录旧 ci_test、ab_validate、cd_release 中哪些证据失效。不使安装准备或无变化的需求计划失效，不宣称后续验证通过。前置缺失或无法继续时，在固定 result.json 写 requirement_plan_required/failed 和可选 reason，详细诊断保存到业务记录。
