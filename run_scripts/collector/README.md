# 批次证据收集

skill 模式的组件和顺序修复使用 `repair_skill_order.py`，独立复查使用 `review_skill_order.py`。每份 `collected.json` 引用 verification 下的 `skill-execution.json`（原始委派、回执、状态产物及 CLI/rollout 交叉覆盖）和 `skill-order-audit.json`（已声明门禁及本地组件）。本地组件不作为部署上的平台测试提交；平台精确时间未知继续影响时长维度，已证实的业务通过和结果观察可用于顺序门禁。原始证据、历史规则、失败和等待缺口保留。

```sh
python3 -B run_scripts/collector/repair_skill_order.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/skill-order-20261130 --apply
python3 -B run_scripts/collector/review_skill_order.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/skill-order-20261130
```

外部 Ariadne 顺序补证使用 `repair_ariadne_order.py`，按原始 `routing.decided`、批次和节点记录保留每次外部执行、失效声明及业务关联。它只重算历史 `scoring.json` 已分配的门禁；未分配分值的 prepare/需求/实现主线边保留为诊断。每次运行的 `collected.json` 引用 `collection/verification/ariadne-execution.json` 和 `ariadne-order-audit.json`，原始任务及候选快照不改写。其他模式只重验共享校验器的签名，不改事实和分值。

```sh
python3 -B run_scripts/collector/repair_ariadne_order.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/ariadne-order-20261130 --apply
python3 -B run_scripts/collector/review_ariadne_order.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/ariadne-order-20261130
```

已归档结果的证据修复入口是 `repair_archived.py`。它先保留原收集、评分和成功标记，按原始事件修复可恢复字段，重算已声明配额的评分，并保存逐字段审计；不调用模型、不重跑被测任务、不改写原始证据或历史 case 快照。先执行不带 `--apply` 的试算，通过后使用相同审计目录加 `--apply` 发布。`--workers` 默认 4，`--run case/mode/repeat-N` 可限定单项。

```sh
python3 -B run_scripts/collector/repair_archived.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/effect-full-20261130
python3 -B run_scripts/collector/repair_archived.py run_scripts/batches/ariadne-effect-full \
  --audit-dir run_scripts/repair-audits/effect-full-20261130 --apply
```

发布和评分共用事实校验：检查候选关联、平台与业务状态、时间边界、统计值及引用行号。原始证据、验收配置和独立验证文件的内容指纹参与有效性判断；评分器拒绝过期收集逻辑或被改动的证据。已确认缺失的中间候选和等待/Completion 日志继续保持未知。

这是效果对比 runner 和消融 runner 共用的唯一收集入口。支持原四种模式 `ariadne_traex`、`traex_skill`、`native_traex`、`code_traex`，以及四种消融模式 `ariadne_full`、`ariadne_no_objective_completion`、`ariadne_summary_only_context`、`ariadne_skill_only`。后处理模式表独立于两个 runner，不改变它们各自支持的运行方式。

启动执行器后，可以另开终端在 batch 的父目录启动收集器；也可以等实验结束后再启动：

```sh
ROOT=/data00/dev_sim_benchmark
python3 -m pip install -r "$ROOT/run_scripts/collector/requirements.txt"
python3 -B "$ROOT/run_scripts/collector/collect.py" demo-01 --concurrency 4
```

第一个参数可以是 Batch ID（从当前 shell 工作目录寻找 `$PWD/<batch_id>`），也可以是 **batch 目录本身的绝对路径**。目录不存在就报错，不创建。`--concurrency` 是同时收集的 repeat 数，默认 4；脚本不设收集执行时限。默认调用本机已登录的 `traex`，也可用 `--trae-command /绝对路径/traex` 指定入口。收集会调用模型，但不执行评分或重新跑被测任务。

每次收集先生成 `collection/tool-events.json`，按原始会话、turn 和 `call_id` 关联工具提交、`CommandExecution.started_at_ms/completed_at_ms` 及结果返回时间。入口 `collect-input.json` 提供索引路径；索引只用于导航，最终证据引用原始归档文件及事件位置。公共规则与 `prompts/` 下各运行方式的采证提示一起传给收集 TRAE：Ariadne 沿节点和执行清单定位内部会话，CodeFlow 沿本轮 trace 和各节点会话定位，原生 TRAE 从根/子会话实际动作识别阶段，skill 方式以阶段产物导航并回查原始工具事件。四种消融模式共享 Ariadne 采证提示，并保留原有消融开关核验。

发布前校验明确关联到单阶段命令的时间：原始起止存在却填 `null`、时间与原始事件不一致或用截止后结果倒填时，进入现有自动修正流程。混合命令只提供整体命令区间，分析/实现/review 的多动作过程需按实际证据建立边界；不自动填业务状态或改变评分。`parameters.tool_event_ref` 可显式声明 `session_id`、`turn_id`、`call_id` 和 `scope`（`stage_command`、`command_container` 或 `action_sequence`）。

`success.json` 记录 `tool_events_version` 和 `collector_logic_signature`（公共解析、收集代码、公共及当前方式提示的摘要）。下一次启动收集器时，缺版本或摘要不匹配的旧结果自动重收，无需改 case 或加 `--force`；重收发布的新结果会通过现有评分输入签名触发重评。运行中的旧进程需要重新启动才加载新代码，代码或提示在当前尝试期间改变时不发布旧候选。

可通过 `--model <MODEL1,MODEL2,...>`（或 `-m`）按顺序指定收集模型，例如：

```sh
python3 -B /data00/dev_sim_benchmark/run_scripts/collector/collect.py \
  /data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full \
  --concurrency 4 --model GPT-6.1-Sol,Seed-Evolving
```

每个 repeat 从列表第一个模型开始，当前模型传给首轮 `traex exec --model <MODEL>` 和自动修正的 `traex exec resume <thread_id> --model <MODEL>`。支持逗号两侧空格，空模型项会报错。模型名称和可用性由 CLI 校验；不传模型时使用 CLI 默认配置。

每次 exec 连续 **30 分钟没有任何 stdout/stderr 新增输出**时，终止该执行，通过监督器 TERM/KILL 并回收全部本地子进程；清理未完成时保持运行锁和并发名额。确认清理完成后，删除该 repeat 的整个 `collection/`，按列表顺序换下一个模型，用新会话从头收集；最后一个模型也超时则回到第一个，持续循环。自动修正阶段超时也会清空目录并从首轮重新开始。单个模型或默认配置超时则重试同一模型。JSONL 状态事件也算输出，脚本自身的心跳不算；每次新增输出都重新计时，整项总耗时不限。

轮换记录保留在批次 `postprocess-events.jsonl` 的 `collect.model_rotated` 事件和终端进度中，包含前后模型和无输出时长。原 `workspace/`、`evidences/`、`case_snapshot/` 保留；重新收集会使旧评分成功标志失效。轮换前核验运行、输入和目录代次，目录被替换或输入改变时停止旧尝试。Ctrl-C/SIGTERM 中止运行并回收子进程。自动轮换由无输出超时触发，其他执行或校验错误仍按原失败流程处理。

更换模型不会自动覆盖已有有效收集结果；需要重收时加 `--force`。

- 收集已结束并归档的 repeat：沿用 `finished.json` 的完成运行；没有该标志时，也收集已有 `result.json` 实际结束记录、`evidences/collect-input.json` 和 `messages.json` 的失败运行，包括 `incomplete`。同一运行锁释放且执行侧 `.child.json` 已清理后才处理；执行器仍在运行时，每 30 秒重新发现新归档。执行中的运行或归档尚未就绪的运行继续列为 `unfinished`。
- 失败运行保留原始 `run.status`、截止时间、错误和已完成事实。全部计划消息、需求轮和验收项仍须输出；缺失字段填 `null` / `unknown`，没执行的阶段不造尝试，不补投消息或补跑平台任务，不用最终工作区倒填早期交付。收集成功只表示事实校验通过，实际得分由评分器按各项证据计算。
- 逐 repeat 从 `case_snapshot/case.json` 读取 `evaluation.collection`，按其中声明的收集 Markdown、验收规则和 JSON Schema 工作。不从当前 case 源目录取替代版本。运行事实以 `evidences/collect-input.json`、消息、会话和快照等本次归档为准。
- 收集 Agent 的 CLI 工作目录是 `collection/verification`。指令要求独立验收只在这里保存副本和日志，不回写运行证据。TRAE 使用 `--dangerously-bypass-approvals-and-sandbox`：虽然保留 `--sandbox workspace-write` 参数，bypass 会跳过审批和沙箱，工作目录不是权限边界；仅在专用可信评测环境运行。
- 默认仅在 `collection/success.json` 的身份、输入签名及 `collected.json` 摘要仍匹配时跳过；否则等旧进程回收后清空现有 `collection/` 并重收。加 `--force` 对每一轮输入重收一次，不会每次扫描重复执行。不会清理 `workspace`、`evidences` 或 `case_snapshot`。
- 前台打印进度、当前命令日志路径和每 30 秒的心跳；详细日志可用 `tail -F` 查看。中断和主进程退出共享[本机子进程回收机制](../runner/README.md#批次与恢复)。

**动态补收集的删除目标是具体运行下面的子目录**：`<batch>/<case>/<mode>/repeat-N/collection/`。收集器运行期间删除该目录，只会重新收集这一项；不会重跑执行，也不会重新收集其他 mode/repeat。删除 `evaluation/` 不触发收集。输入版本更新也会触发重新收集；仅修改日志或删除一个成功标志，不作为子目录删除触发。收集失败不会无限自动重试，修正后删除该子目录或更新输入再补做。

重新收集会使同一项旧评分的成功标志失效；评分器运行时会等新收集成功后重评。收集和评分始终使用本轮 `case_snapshot` 与归档证据，修改原用户任务后应先重跑执行。输出发布前重新核对输入和目录仍属于这一轮，不能把旧候选写入重建后的目录。

新版执行器、收集器、评分器分别持有自己的阶段锁，可以处理不同运行；同一个 `case/mode/repeat` 共用位于批次 `.run-locks/` 下的锁，执行、收集、评分依次进行。锁不放在可删除的运行子目录里，子进程清理期间也继续持有。旧版独占 `.batch.lock` 的进程仍会阻止新版同时启动；升级需要先结束旧进程。执行器停止且当前收集任务处理完后，收集器正常退出，不永久监听。脚本代码更新需要重新启动才能生效。 内部 `.benchmark-generation` 标识用于区分被删除、重建的目录，请勿单独修改。

```text
repeat-N/collection/
├── collect-input.json       # 本次 Agent 的输入导航
├── agent.stdout / .stderr   # 首轮 Agent JSONL 和 CLI 诊断
├── repair.stdout / .stderr  # 第一次同会话修正的日志
├── repair-2.stdout / .stderr  # 第二次修正的独立日志
├── repair-3.stdout / .stderr  # 第三次修正的独立日志
├── validation-error.json    # 最近一次校验错误
├── validation-error-N.json  # 各失败轮的校验错误，N=0..3（0 为首轮）
├── candidate.initial.json   # 首轮不合格的原文件（当时存在且为普通文件时）
├── candidate.repair-N.json  # 第 N 次修正后仍不合格的候选
├── trae-sessions/           # 本次收集会话记录，不含登录凭据
├── verification/            # 候选 JSON 与独立验收日志
├── collected.json           # 通过校验后发布的正式收集结果
└── success.json             # 正式结果发布后写入，含 SHA-256、会话 ID 和修正标记
```

Agent 正常结束、单对象 JSON 可解析、case 的 Schema 和关键的运行身份、消息、交付窗口与证据引用检查都通过，才写成功标志。标志表示收集完成，不表示需求或阶段通过，也不代表证据缺口已消除。

消融证据校验位于 `run_support.py`，只对消融模式启用。核验 `ablation.json`、实际 CLI 调用及响应后判断 Completion 是否关闭；关闭时拦截指标不适用，不能记为完整日志下的 0。兼容旧 `runtime-starts.jsonl`。CLI 已输出有效终态后异常退出时，保留原始错误，核对 stdout 的 session、turn 和终态后仍可收集；旧 `accepted=false` 记录也可据原响应核验。普通效果模式的原有校验和输入签名保持原结构，评分规则不在收集阶段变更。

收集会话会落盘，不使用 `--ephemeral`。首轮正常结束且候选文件读取或校验失败时，最多自动修正 **3 次**，加上首轮最多 4 轮；任一轮通过校验就立即发布结果。核对 stdout `thread.started.thread_id` 和落盘 `session_meta.payload.id`，在相同工作目录及 CLI home 中用显式 `exec resume <thread_id> -` 发送原任务背景、输入/Schema/候选文件路径和本轮最新校验错误，注明当前修正次数。所有修正轮都必须回报同一 ID 并正常结束，且运行输入和目录代次保持一致。每轮独立保存日志、错误和仍不合格的候选，成功标志的 `repair_attempts` 记录实际修正次数。首轮或修正轮的进程、会话异常不会继续修正；第 3 次修正仍不合格时写失败记录，不发布成功结果。无输出超时仍按模型轮换规则从头重收。

失败时写 `error.json`，保留诊断、不写成功标志。下次重跑收集器仍按原规则清空未完成的 `collection/` 并从新会话开始。脚本有失败则退出码为 1，批次锁占用时为 75。最后一行 JSON 汇总每次运行的最新 `collected`、`skipped`、`failed` 和 `unfinished`，另记录本次调度的 `started`、`requeued` 次数。批次 `postprocess-events.jsonl` 保留各次启动、结束及独立尝试 ID。

本地替身测试（不调用模型）：

```sh
python3 -B -m unittest discover -s run_scripts/collector -v
```
