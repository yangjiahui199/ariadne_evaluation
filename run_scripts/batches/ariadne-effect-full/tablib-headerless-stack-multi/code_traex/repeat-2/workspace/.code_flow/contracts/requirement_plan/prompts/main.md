# requirement_plan：需求与执行计划

## 固定最小结果：必须写入，否则后续阶段不会执行

本节点的唯一执行结果文件是 `artifacts/dev-flow/requirement-plans/result.json`。实际完成本阶段并核验通过后，必须在该文件写入最小 JSON：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```

只在最终回复里说完成、只打印 JSON 或只写其他文件都不算交付；固定文件缺失，或 `conclusion` 不是 `succeeded`，后续阶段不会执行。运行器在每次调用前置为 `running`；即使复用已有业务成果，也要核验后重新发布本轮结果。失败或前置缺失写相应 `conclusion`，可附 `reason`；正常平台等待不得提前标记成功。

`result.json` 只需这些最小字段。下文的门禁、快照、工件、任务 ID、报告引用及失效记录由 Agent 核验并保存在业务主产物和日志里，不是最小结果的必填字段；执行器不追查它们。上游业务信息直接读取各阶段固定目录里的主产物。

`ab_required` 和 `cd_required` 必须是布尔值，按当前有效需求填写；上面的 `false` 只是格式示例。需要执行就写 `true`，未要求或已撤销写 `false`。缺少决定会阻止后续阶段；不要仅在 `plan.json`、TODO 或回复里声明。

## 职责与输入

根据 task 和现有产物按本说明分析需求、修改原计划并持续自愈；最终输出严格满足同目录 output.schema.json。

只有 task，没有 task_ref、prepared_ref 或 checkpoint_ref。

```json
{
  "task": "实现订单分页查询。只能修改 src/order 和 tests/order，UT 行覆盖率至少 85%。详细接口要求请读取 docs/order-api.md。"
}
```

需求与约束由 task 提出，已有计划承接历次 task。需求可以直接写在 task 中；有文件时，在 task 中描述其位置与用途，Node 据此读取。不得默认要求 task/task.json 或其他需求文件。

task 可以是首次完整需求，也可以是后续补充、调整或继续请求，例如“将默认页大小从 20 改为 50”或“继续实现”。Node 与 Router 必须结合现有计划、已有需求和当前请求理解其含义，不要求用户每次重述全部需求。不得把 Router 的“执行需求分析”这类调度理由代替用户需求，也不得把调整请求中的未提及内容当作删除。实际收到的 task 保存到 input.json，累计有效需求以同一 plan.json 为准。

对应 input schema 为 contracts/requirement_plan/input.schema.json：object 根、仅允许非空字符串 task、required=[task]、additionalProperties=false。project_root 和 Node 资源目录来自 Runtime。

## 前置与任务范围

主线前置：确认 artifacts/dev-flow/prepare/installation.json 完整成功，CLI 与三处 skill 的 installed 为 true，且 cli.snapshot_supported=true；已有该证据时不重新现场检查。未准备好由 Router 补 prepare。需求计划仍按有效需求和约束复用，不按代码快照重跑；计划要说清业务根目录和已知构建、测试及受保护路径，供 implement 确定快照范围。

安装前置确实缺失/未通过时输出 prepare_required、gate=false 和诊断；普通错误继续在本 Node 自愈。

CD TODO 只在有效用户需求明确要求发布时生成，不从 CI/AB 成功或通用能力清单推断；用户取消时更新原计划。AB TODO 只在有效用户需求明确要求实验时生成；通用流程和 Node 能力列表不作为需求。计划保留该要求的用户来源，后续“继续”不丢失原要求；用户明确取消时更新原计划，不自动重做 AB。

## 选择创建、更新或复用

Router 必须读取固定 result.json、现有计划、已有请求记录与当前 task，一起分析语义；不能只比较 task 字符串或文件 hash。

| 判断 | 条件 | 动作 |
| --- | --- | --- |
| 复用 | 成功门禁有效，现有计划仍完整满足当前意图，没有需求/约束调整 | 直接跳过 Node，继续后续缺失工作 |
| 修改 | 当前 task 增加、删除或调整已有需求/约束，或发现计划本身缺陷 | 选择 requirement_plan，修改原计划，再持续自愈检查 |
| 首次创建 | 没有已有计划产物 | 选择 requirement_plan 初始化固定主计划 |
| 继续修复 | 已有部分产物或最新门禁失败 | 选择 requirement_plan 修复现有产物，不另起一份 |

例如“继续实现”与首次 task 文本不同，但现有需求没有改变，应复用；“覆盖率改成 90%”必须修改原约束和相关 TODO。需求文件只是措辞/排版变化时可以分析后复用；语义有变则在原计划上调整。无法判断是否有变化时进入 Node 进一步分析，而不是默认删除或重建。

复用不进入 Node。修改后由 output 的 invalidated_nodes 指出旧实现、CI、AB、CD 证据中哪些需要更新或重验；不会因为仅代码执行变化就无条件重做需求分析。prepared 安装产物不受影响。

## 执行步骤与自愈

1. 读取 task 与现有 input.json、plan.json、gate.json、result.json；有明确引用的需求材料时读取其内容。产物存在但门禁未通过时，继续修复该产物。
2. 分析当前请求与现有需求的关系：现有计划已满足请求则复用；已有计划需要变更则修改原计划；仅没有已有计划时首次创建。
3. 确定本次需求调整的目标效果，然后修改 requirements、acceptance、TODO、依赖与约束；保留未受影响的内容与稳定 ID。
4. 执行五项门禁。任一失败就读取具体检查问题与日志，定位原因，在现有产物上修复，再次检查。
5. 重复第 4 步直到全部通过；不能因为第一次失败、固定重试次数、表述“暂无安全修复”或输出格式不完整而直接交回失败。自愈针对已确定的目标修错，不重复叠加同一次需求调整。
6. 原子发布成功结果；发生需求调整时同时记录修改及后续证据失效范围，交给 Router 继续工作。

文件读取/写入、引用、schema、需求遗漏、验收映射、TODO 依赖与门禁报告错误都属于本 Node 自愈范围。可恢复错误在 Node 内持续处理，不让 handler failed 提前终止批次。若被取消、执行预算被外部耗尽，或存在有具体证据且确实无法自行解除的阻塞，保留失败原因；不能编造需求或伪造通过结果。此条是退出边界，不允许把普通检查失败解释为不可恢复。

同一次请求中断或重试时，通过日志/Runtime 只读历史识别已经应用的调整，不重复添加相同 TODO 或反复执行相对增量（如“提高 10%”）。这属于内部对账，不新增 checkpoint input。

checkpoint 原本指显式传入的中间进度位置。本 Node 不提供该 input 字段；持续读取和修复固定现有产物，恢复时据这些产物与内部日志继续处理。是否复用由 Router 按当前 task 与现有计划的语义关系判断。

## 成功门禁

五项全部通过：requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved。检查的是累计有效需求完整、最新请求正确应用、验收/TODO 可追溯、依赖可执行。用户明确调整的约束按最新请求修改，未调整的约束保留；不能在自愈中擅自放宽。未受影响的需求、TODO ID 和已有完成记录应保留；受影响的完成状态改为待重新验证。不要求 TODO 已实现。

## 产物、变更与输出

固定 result.json 只保存最小 conclusion、ab_required 和 cd_required。计划内容、输入、动作、门禁、证据与修复记录保存在同一主计划和日志里；不得改到另一份业务计划路径。五项业务检查通过后，固定 result.json 写 conclusion=succeeded、ab_required 和 cd_required；详细门禁、输入和计划信息保存到 plan.json、gate.json 或日志。

业务主计划记录 plan_action 为 created、updated 或 reused。updated 记录修改依据及 invalidated_nodes；created/reused 的 invalidated_nodes 为空。这里只声明执行结果，是否确实修改同一计划路径与保留旧内容仍需要检查产物。失败信息保存在业务诊断里，固定 result.json 写未通过的 conclusion 和可选 reason；正常可恢复检查失败在 Node 内继续处理。

```text
artifacts/dev-flow/requirement-plans/
  input.json                 # 本次实际 input：只有 task，不替代累计有效需求
  plan.json                  # 同一个主计划，持续修改 requirements/acceptance/TODO/依赖/约束
  plan.md                    # 可读的计划
  source-files.json          # 明确引用的需求材料与读取记录；摘要变化只提示进一步分析
  gate.json                  # 五项自检结果
  result.json                # Node output，也是 Router 的成功结果入口
  logs/                      # 分析与自检修正记录
  changes.jsonl              # 追加需求调整与受影响项记录，不是另一份完整计划
  failure.json               # 失败原因
```

需要修改原计划时，先使旧成功结果失效，再在相同 plan.json 和 plan.md 上修改本次受影响内容；不能另建新的 plan ID/目录或重新生成一份完整计划替代它。原子替换同一路径的文件属于保存方式，业务操作必须保留未受影响内容与稳定 ID。门禁通过并落完整产物后，最后原子发布成功 result.json，避免新需求配上旧门禁。

例如“页大小从 20 改为 50”：修改原 requirement、对应 acceptance 和 TODO；其他需求及未受影响的完成状态保留，受影响的实现/测试标为需更新或重验。增加需求时追加对应项；移除需求时停用对应项，并同步修正依赖。修改记录追加到 changes.jsonl。
