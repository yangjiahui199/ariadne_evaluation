# Ariadne 消融实验

本目录维护独立的消融执行器、进程监督器和执行测试。执行器不导入原 runner 或公共后处理的代码；两个 runner 各自维护执行逻辑。case 定义与 dev-sim skill 沿用仓库现有数据；工作流使用专用的 [dev_flow_ablation](../depends/dev-flow-ablation/README.md) space。两类运行统一使用 `run_scripts/collector/collect.py` 收集和 `run_scripts/evaluator/evaluate.py` 评分，不在本目录保留另一份后处理实现。

## 四组模式

| `modes[].id` | 初始工作区安装 | Objective Contract / Completion Gate | 上下文 |
| --- | --- | --- | --- |
| `ariadne_full` | `depends/dev-flow-ablation/.ariadne`，仅包含 `dev_flow_ablation` Router 和 Nodes | 开启 | 原生渐进读取 |
| `ariadne_no_objective_completion` | 完全相同的 DevFlow | 同时关闭 | 原生渐进读取 |
| `ariadne_summary_only_context` | 完全相同的 DevFlow | 开启 | `summary_only` |
| `ariadne_skill_only` | 仅 `depends/dev-sim` → `.trae/skills/dev-sim` | 开启 | 原生渐进读取 |

四组均通过同一 Ariadne CLI/Runtime 和宿主 TRAE 配置运行，不强制指定 Router。前三组安装完全相同的 `dev_flow_ablation/default` Router 和该 space 下六个 Nodes，不安装原 `dev_flow` space。原效果执行器仍使用 `depends/.ariadne`。第四组由内置 Router 自行处理任务，通常使用 `task/default → task/agent`；其内置 Agent 使用 `reuse_latest:traex`。如果第四组的 case 初始材料已有 `.ariadne/nodes`、`.ariadne/routers` 或 `.trae/skills/dev-flow`，准备失败，避免把带工作流的环境误记为仅 skill。

消融 Router 保留阶段顺序、业务前置和有效成果复用。Node 内仍持续监控和自愈，不增加固定轮询次数或提前退出要求。Node 调用返回但业务未完成时，Router 如实提出 `end(kind=failed)`，不主动重新调度或回退；只有当前执行、当前轮次尚未解决的 Completion 反馈才触发补跑。新用户消息照常调度，旧轮次反馈不阻止新请求。关闭 Objective/Completion 的组会按终止提议结束；Node 本身一次执行完成时仍可正常完成，不能保证所有样本都产生拦截。

`evidences/ablation.json` 保存 `workflow_space`、实际 `dependency_source` 与安装指纹。业务产物仍写入 `artifacts/dev-flow/`，输出的业务 schema 标识沿用原定义；Node ref 与配置引用使用 `dev_flow_ablation`，公共收集评分继续读取相同业务证据。

此变更只作用于之后启动的执行器。已运行的进程不热加载代码，已准备的工作区和已结束记录保留原安装；重新度量新工作流使用新 Batch ID，避免在同一批次混用两份工作流。

`summary_only` 隐藏 Ariadne 提供给模型的持久化上下文引用及历史锚点，包括 source/read hint、历史 turn/output/event 列表、旧执行和近期已完成 Step；保留当前阶段材料、当前目标和进度摘要。它同时消融这些读取接口与锚点，不只是删除一段“渐进读取”指令。工作流、skill 和业务文件仍存在于工作区，设置不提供操作系统级文件读取隔离。

## 实验定义与启动

运行条件为 Linux、Python 3.11+、Node.js 22+、Git、已安装支持 `start/submit` 消融参数的 Ariadne（本机已验证 `0.1.15`）及已登录的 TRAE。case 的构建工具和 `dev_sim` 按现有准备流程处理。收集和评分依赖使用 `run_scripts/collector/requirements.txt` 和 `run_scripts/evaluator/requirements.txt`。

实验目录必须是绝对路径，含 `experiment.json`。必填字段保持原结构：`experiment_id`、`description`、`case_ids`、`repeat`、`trae_homes`、`modes`。`git_baseline` 默认 `true`；模式可单独覆盖它。任务数为 case × mode × repeat，home 池空位仅用于派发已有任务。

任务基础顺序是 **case → repeat → 运行方式**，case 和方式分别沿用配置数组顺序。例如先安排 case A 的 repeat-1 四种方式，再安排 A 的 repeat-2，随后进入 case B。`--dry-run` 展示基础顺序；实际每次派发按动态 case 优先级重新选择。

有空位时，当前已有派发/运行任务的 case 优先，其次是已启动过或有历史记录的 case，最后是新 case。同级按 case 配置顺序，同一 case 内按 repeat 从小到大；同一次 repeat 内，未启动的其他方式优先于重跑，最后按方式配置顺序。续跑会从结束标志、运行结果或目录代次标记恢复历史状态；删除目录触发的重跑也按这些规则选择，不固定排在队尾。

同一 repeat 的四种方式全部派发后，不需要等它们都结束才启动下一次 repeat；有空位就继续填充。已运行任务不会被抢占，CLI 调用保持原形式，并发按当前 home 池控制。这只控制本地任务派发，不影响模型服务端的排队规则。两个 runner 分别实现相同调度，不导入对方代码。旧运行进程不热加载代码，重新启动 runner 后才使用新策略。

### Home 池与动态并发

顶层 `concurrency` 已移除。实验通过 `trae_homes` 配置登录凭据来源和各自的最大并发，例如：

```json
"trae_homes": [
  {"id": "researcher-02", "home": "/root/.trae/cli", "concurrency": 25},
  {"id": "researcher-04", "home": "/opt/reviewer/trae/researcher-04", "concurrency": 25}
]
```

每项必须包含 `id`、绝对路径 `home` 和非负整数 `concurrency`；目录中须有已登录的 `auth.json`，ID 和解析后的目录不得重复。并发按当前 batch 内的 `case × mode × repeat` 运行计数；两个 home 各 25 时最多同时派发 50 个运行，没有额外的总并发限制。不同 batch 分别按各自的 experiment 计数。

调度器保留 case → repeat → 方式的动态优先级，先选择最高优先级的任务，再分配有空位的 home；多个 home 有空位时，优先选择当前使用比例较低的 home，同级沿用池子数组顺序。一次运行从准备开始到全部消息结束固定使用选中的 home，等待本地执行锁的已派发任务也占名额，子进程未清理完时继续占用名额。

运行器每 **30 秒**重新读取原 experiment.json 的 home 池，home 池和 `max_cpu_load` 参与动态刷新，case、方式和 repeat 的计划保持启动时的定义。新增 home 或增大上限会开放空位；降低上限不会中止已有运行，使用量降到新上限以下后才继续派发；删除 home 后，该 home 的已有运行继续完成，后续运行使用其余 home。上限 0 或空池可暂停新派发，仍每 30 秒重读；配置暂时缺失或无效也暂停新派发，恢复有效配置后继续。恢复批次时重新读取当前池子，已完成的运行仍按原规则跳过。

可在原 `experiment.json` 顶层增加 CPU 门槛，启用逐个启动：

```json
"max_cpu_load": "80%"
```

`max_cpu_load` 使用 Linux 的 **1 分钟 load average**（`top` 的 load average 第一项），是主机负载数值，不是 CPU 使用率百分比。可以配置为有限非负数（例如 `6.4`），也可以写成 `"80%"` 这样的百分比字符串（0%～100%，可带小数）。百分比按主机在线逻辑 CPU 数换算：`门槛 = CPU 数 × 百分比 / 100`，8 个逻辑 CPU 上 `"80%"` 等于 load `6.4`。这是归一化 load，不是采样得到的实际 CPU 使用率；load 本身可超过 CPU 数，因此归一化 load 也可能超过 100%。只有实际负载 **严格小于** 门槛才允许启动，等于或超过门槛就等待。配置 `0` 可暂停新启动；删除字段或设成 `null` 恢复原来的立即填满空位方式。现成实验未设置该字段时保持原行为。

启用后，同一 batch 的所有 home 共用一个启动节奏：首次有空位时立即检查负载，通过后只启动一个 `case × mode × repeat`；从这次实际开始起至少等待 **5 分钟**，再检查并启动下一个。检查不通过或负载读取失败，则再等 5 分钟重查。已有任务完成、增加 home 名额或删除运行目录触发补跑，都不会绕过间隔；等待执行锁的任务也不会积攒后同时开始。不同 batch 分别控制自己的启动节奏。

门槛与 home 池一起每 **30 秒**重读；更新门槛不重置 5 分钟计时，下一次负载检查使用最新值。等待时仍保持配置刷新、心跳和中断响应，已有运行继续完成。终端 `[cpu-launch]` 日志记录实际 load1、当前门槛和启动／等待结果；心跳中的等待任务标为 `wait for CPU launch slot`。

home 条目支持可选布尔字段 `disabled`，缺省或 `false` 表示启用，`true` 表示停用。停用条目不参与派发，也不要求其目录当前仍有 `auth.json`。运行因 `Too many requests`、HTTP 429、rate limit 或配额耗尽等明确限制错误失败时，运行器立即从进程内可用池移除对应 home，并在原 `experiment.json` 的条目上写入 `"disabled": true`；已有运行继续使用原分配。判断只针对本次执行最后一轮的模型调用：直接 TRAE 使用本次进程最后的终态错误；CodeFlow 使用本次 CLI 输出指向的 trace 中最后启动节点的终态错误；Ariadne 使用当前 CLI 错误或本次调用新增的最后一条模型执行结果。显式终态覆盖之前的重试日志，不扫描历史 turn、整个 session 或 setup 日志。当前最终调用成功、编译等其他错误，以及任务正文或成功响应中的同名文字，都不会因为旧的限流记录停用 home。`result.json.model_call` 记录当前调用及调用前已有的模型记录标识，供上述定位使用。

人工恢复时，在原 `experiment.json` 中删除该条目的 `disabled` 字段，或改成 `"disabled": false`；下一次 30 秒刷新自动重新加载并开放派发。所有 home 都停用时，待派发任务继续等待刷新。写回会读取最新配置并原子替换，通过同目录的 `experiment.home-pool.lock` 串行化多个运行器的更新；若写回失败，保留进程内停用状态并在刷新时重试。批次 `run-events.jsonl` 的 `home.disabled` 事件记录运行、home、限制类型、证据位置和是否已成功持久化。

实际子进程的 `TRAECLI_HOME` **直接指向池子中选中的 home**，运行器不复制、删除或修改该 home 的 `auth.json`。TRAE 读取同一份凭据，后续更新不再受私有副本影响。共享配置与技能仍由 `TRAE_HOME` 控制；启动 runner 时设置的 `TRAECLI_HOME` 不再选择账号。Ariadne 的内部 TRAE、直接 TRAE 模式和 CodeFlow 的 TRAE 都继承该运行的环境，多轮消息固定使用同一 home 和显式 thread ID。环境中的 ByteCloud AK/SK、Bearer 和 JWT 覆盖项会被移除，使用选中 home 的凭据。

TRAE session 运行时写入选中的 home 下的 `sessions/`。运行结束并确认本地子进程退出后，运行器根据本次原始命令、Ariadne 的 AI/节点调用记录和 CodeFlow 的节点日志提取实际 thread ID，利用本地 thread 数据库的父子关系补齐子会话，再将这些 rollout 与其 `.artifacts` 工具日志复制到 `evidences/trae/sessions/`。不按 cwd 或运行时间挑选，也不复制整个共享 home 的 session 树；原 home 的记录保留。`evidences/trae/session-index.json` 列出归档范围和缺失记录。Ariadne 自身的 session 仍写入 `.runtime/ariadne/sessions/`，结束后归档到 `evidences/ariadne/sessions/`。

`evidences/run-home.json` 记录 home ID、来源目录和实际 `trae_cli_home`；`run-events.jsonl` 的运行起止事件也记录分配结果。凭据不归档。心跳按 home 显示占用数和上限，池子被移除但仍有运行时显示 `removed`。
先预览，不会创建 batch 或调用模型：

```sh
ROOT=/data00/dev_sim_benchmark
python3 -B "$ROOT/run_scripts/ablation/run.py" \
  "$ROOT/run_scripts/expers/ariadne-ablation-full" ablation-preview --dry-run
```

去掉 `--dry-run` 正式执行。默认 batch 放在启动时 shell 的 `$PWD/<batch_id>`，也可用 `--batch-root <父目录>` 指定。

现成实验配置：

- `run_scripts/expers/ariadne-ablation-full`：25 个 case × 4 组 × 2 次，共 200 个运行；Home 池和并发参数以保留的 `experiment.json` 为准。

模式通常只需 `id`。可选 `command` 是 Ariadne CLI 的 argv 前缀，默认 `["ariadne"]`；与原效果 runner 一样，通过外部子进程执行命令。指定其他 Ariadne 安装时例如：

```json
{
  "id": "ariadne_full",
  "command": [
    "node", "/path/to/ariadne/dist/ariadne/cli/index.js"
  ]
}
```

默认通过 PATH 调用 `ariadne`。运行器不导入 Ariadne 的内部模块或注入启动函数，全部四组都直接执行 CLI。自定义 CLI 必须支持相同参数、JSON 输出和持久化 session；旧 CLI 若拒绝消融参数，本次运行失败，不切换到中间层。不支持 `trae_command`、`trae_args`、`timeout_seconds` 或在 `command` 前缀中覆盖受控启动参数；每组设置由固定模式定义决定。旧配置中引用已移除中间脚本的 `command` 需改为 CLI 前缀或删除该覆盖。

## 执行和恢复

四种消融方式的 `ariadne start` 和每条消息执行都在独立 Linux PID namespace 中运行。内部进程查询和 `kill` / `pkill` 只能定位本次执行及其后代，不能定位其他 case、mode、repeat 或宿主运行器。外层 process guard 保留宿主 PID 和批次锁；命名空间内的 PID 1 监督原内层 guard，保留退出码、60 秒残留回收、中断和父进程消失时的清理行为。

保持原 UID/GID、root 身份、Linux capabilities、文件路径、共享 `/tmp`、账户 home 和网络访问；不新增效果运行器的文件隐藏或 `setpriv` 限制。需要 `unshare` 及创建 PID/mount namespace 的权限；mount namespace 仅用于重新挂载当前执行的 `/proc`，创建失败停止本次执行，不回退到宿主。多轮继续复用原 session ID、工作区和持久化状态，每条消息重新隔离进程。

`commands.jsonl` 记录原始 argv 和实际包装 argv；`evidences/commands/<命令名>.pid-isolation.json` 记录宿主监督 PID、namespace 和退出码。内层清理或错误报告的 PID 标记 `pid_scope=pid_namespace`，不能直接用于宿主 `kill`。全部后代退出后，遗留的 Ariadne `.interaction.lock` 归档到 `<命令名>.abandoned-locks/`，避免下一轮 PID 复用误判锁仍被占用。重新启动运行器后生效，已有运行进程保持原逻辑；启动命令无需额外参数。

每条外部命令退出后，监督器最多等待 **60 秒**让其本地后代进程自行退出。60 秒后仍有残留时，直接发送 **SIGKILL**，持续回收新收养的后代，直到整棵进程树退出；不先发送 SIGTERM，也不另设等待阶段。无论自然退出还是强制清理，均保留主命令原始退出码，并按真实业务终态保存交付、继续下一条消息或结束 case；强制清理成功本身不会把运行记为 `incomplete`，业务失败仍照实记录。发生强制清理时，`evidences/commands/<命令名>.cleanup.json` 保存原始退出码、等待阈值及被杀进程的 PID、命令行、cwd 等诊断，不使用 `error` 字段。批次中断或批次运行器进程消失时直接强制清理并报错；清理未完成时保留运行锁和并发名额，不提前继续投递或归档。清理成功的诊断与错误报告 `.guard.json` 分开保存，兼容仍在运行的旧版运行器。已启动的监督器不会热加载修改，后续新启动的命令使用 60 秒规则。

每个 repeat 独立归档原 case、执行全部 setup、初始化工作区，并在需要时创建本地 Git 基线。setup 的 `copy_as_workdir`、`copy_into_workdir`（包括隐藏目录）和 `run_in_workdir` argv 语义沿用原规则；失败不能跳过。评估材料不作为用户消息发送，也不安装到工作区。

使用 `ariadne start` 的实际产品 session ID；后续所有消息显式续接该 ID。每条多行消息完整保留为一个 argv 元素，不按行拆轮。单轮仍要求实际终态响应；多轮（计划消息数大于 1）在每次 CLI 返回、进程清理完成且 session/turn ID 及参数核验后，即使结果是 `waiting` 也继续投递下一条计划消息。`failed` / `canceled` 的原始终态仍保留并记错误，多轮继续投递；无有效 JSON、ID 不匹配、进程被信号终止或不支持的状态仍停止。所有轮次固定使用同一产品 session ID。

等待返回不改写为成功，也不伪造 Runtime 的轮次终态：`evidences/messages.json` 保留 `status=waiting`、`turn_ended_at=null` 与实际 `cli_returned_at`，下一条消息记录 `continued_after_waiting=true`。这类交付快照使用 CLI 返回边界，标记 `boundary_event=cli_returned_waiting`；评分仍依据原始事实和 case 截止事件，缺少真正的结束事件时不倒填。`ablation.json.allow_waiting_for_multi_turn` 记录实际投递策略。中间 waiting 后最终取得终态可正常收尾；末条消息仍 waiting 时保留 `incomplete`，不生成 `finished.json`。

公共采集和评分会交叉核验上述策略、计划消息、CLI 调用、原始 stdout、session/turn ID 和实际返回时间，将通过核验的边界写入 `collection/verification/ariadne-execution.json` 的 `waiting_dispatch_boundaries`。严格投递顺序的多轮 case 也使用该边界校验下一条消息的发送时间；其他业务门禁和截止事件继续使用原有证据。

所有可接受状态的回复均从原始 `outputs` 提取，仅匹配当前 session 和 turn 的 `ask`、`final`、`error`，保留其 `created_at`；兼容旧响应中的 `turn.terminal_output`。进度输出和其他轮次的回复不会混入本轮。

最新 Ariadne CLI 已支持在 `start/submit` 上使用 `--no-objective-runtime` 和 `--summary-only-context`。关闭 Objective/Completion 的组在每次 `start/submit` 加前一个参数；摘要上下文组在每次调用加后一个参数；另两组不加消融参数。参数不只在首轮传递，因为每次 CLI 调用都会启动新的 Runtime 进程。同一个 session 通过持久化状态恢复。没有中间脚本、server 或 HTTP 调用。

例如，关闭 Objective/Completion 的组实际执行：

```sh
ariadne start --project-root "$workspace" --ariadne-home "$runtime_home" --json --no-objective-runtime
ariadne submit --project-root "$workspace" --ariadne-home "$runtime_home" --json \
  --no-objective-runtime --session-id "$session_id" -- "$message"
```

`commands.jsonl` 保留实际命令及退出记录；`cli-invocations.jsonl` 保留有匹配 session 和 JSON 响应的 CLI 调用、请求参数、退出码、原始 stdout 路径。它是 CLI 参数被接受的证据，不声称读取了 Runtime 内部设置。

CLI 已返回有效响应后，资源清理等错误仍可能令进程以 `70` 等异常退出码结束。调用记录分别保留 `accepted` / `response_verified`、`expected_exit` 和原始 `exit_code`，不会把退出异常改写为成功。已有终态的运行继续保留为 `finished_with_errors`；收集和评分会核对原始 stdout 中的终态、session ID 和 turn ID 后处理这次运行，不仅凭异常退出码拒绝它。旧记录即使写了 `accepted=false`，也可用同一原始响应核验，无需重跑开发任务。没有有效终态响应、ID 不匹配或 CLI 拒绝参数时不作此放行。

batch 布局：

```text
<batch_id>/meta.json
<batch_id>/run-events.jsonl
<batch_id>/<case_id>/<mode>/repeat-N/
├── case_snapshot/
├── workspace/
├── evidences/
│   ├── ablation.json                 # 安装依赖、指纹、预期设置
│   ├── commands.jsonl               # 实际命令、参数及退出记录
│   ├── cli-invocations.jsonl         # CLI 接受的参数、session ID 和响应证据
│   ├── messages.json
│   ├── turns.jsonl
│   ├── delivery-snapshots/
│   ├── ariadne/sessions/
│   ├── trae/sessions/
│   └── collect-input.json
├── result.json
└── finished.json
```

同 Batch ID 重新执行时，有 `finished.json` 的运行直接跳过，包括业务失败或旧中间层执行的已结束运行；没有标志的运行在确认旧进程退出后清理重建，从首条消息执行。要重新度量旧已结束运行，应使用新 Batch ID 或删除对应完整 repeat 目录后重跑。新增模式或 repeat 会补跑。不会恢复被中断的会话。消融 batch 的 `meta.json.runner_kind` 为 `ariadne_ablation`，执行器拒绝复用其他类型 runner 的 batch。

运行期间，每 30 秒扫描已配置的运行范围。删除某个**已结束的整个 repeat-N 目录**后，只重新入队该次运行，重新读取原 case 和最新依赖材料。修改原材料本身、只删除 `finished.json`、只删除日志或任务失败本身都不会触发动态重跑。运行中的标识不会重复入队；清理尚未完成时不会覆盖旧工作区。所有任务处理完后退出，退出后删除目录需重新启动脚本。

执行、收集和评分各有独立阶段锁，同一 case/mode/repeat 用互斥锁；旧版批次独占锁也会阻止混用。Ctrl-C/SIGTERM 或主进程消失后，本目录自己的 Linux 子进程监督器负责 TERM/KILL 并回收本地后代，包括脱离原进程组的子进程。

批次、case、消息和 setup 命令不设执行时限，真实模拟 CI/AB/CD 可跨天运行。进程清理的宽限时间和每 30 秒进度日志不是执行时限。外部模型、CLI 和工具自身仍可能有限制。执行器不撤销外部平台已提交的任务。

## 共用收集与评分

执行器不自动调用收集或评分 Agent。消融和效果实验都使用同一组入口：

```sh
python3 -m pip install -r "$ROOT/run_scripts/collector/requirements.txt"
python3 -B "$ROOT/run_scripts/collector/collect.py" ablation-01 --concurrency 4
python3 -B "$ROOT/run_scripts/evaluator/evaluate.py" ablation-01 --concurrency 4
```

在 batch 父目录可直接传 Batch ID，也可传 batch 绝对路径。`--force` 强制重收集或重评；`--trae-command` 指定收集/评分 Agent 使用的 TRAE CLI。生成每个 repeat 的 `collection/collected.json` 和 `evaluation/score.json`。case 的收集 Schema、证据规范、验收窗口、固定评分配额和确定性评分校验沿用原材料。

共用后处理通过 `collector/run_support.py` 独立维护八种模式和消融证据校验，不扩大任一 runner 的运行模式范围。已移除旧的 `ablation/collect.py`、`ablation/evaluate.py` 等重复实现，旧调用命令需换成上面的公共入口。消融证据文件会进入输入签名；普通效果实验仍使用原输入签名结构。运行中的旧收集/评分进程需重新启动后才加载新代码。

收集器只记录事实，不分配权重。关闭 Objective/Completion 的组，须核验所有 `start/submit` 调用均带 `--no-objective-runtime` 且 CLI 已接受，引用命令和响应证据；Completion 拦截覆盖为 `not_applicable`，计数为 `null`，不能报完整日志下的 `0`。CLI 证据不全时不能据此判整个运行不适用。旧归档的 `runtime-starts.jsonl` 仍按原证据支持读取，保留旧结果，不倒填新的 CLI 调用。其他组也不能根据空事件列表推断日志完整。窗口之外的后续补跑不倒填早期交付。

收集/评分支持独立重跑、运行期间新增已结束目录的发现，以及删除其输出目录后的重建；同一次原始尝试和调用不重复记实际耗时。

## 本地验证

```sh
python3 -B -m unittest discover -s run_scripts/ablation -v
python3 -B -m unittest discover -s run_scripts/collector -v
python3 -B -m unittest discover -s run_scripts/evaluator -v
```

执行测试使用外部 CLI 替身，不调用模型或提交模拟平台任务。安装了 Ariadne 时，另通过直接 CLI 验证四组的 `start` 与同 session 的 `submit /status`；只启动空会话和查询状态，不发送开发任务。包含多行消息、多轮 ID、交付快照、终态失败、旧 CLI 参数拒绝、续跑、动态删除重跑、阶段锁和子进程回收。公共后处理测试覆盖八种模式、消融证据、异常退出后的共用收集评分、固定 25/50/25 配额和旧结果兼容性。
