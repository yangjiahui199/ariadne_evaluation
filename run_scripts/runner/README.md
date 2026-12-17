# Experiment 批次执行

效果实验的四种执行方式均使用 Linux PID namespace：`ariadne start` 和每条消息的执行入口各自拥有独立的进程视图，内部 `ps`、`pgrep`、`pkill` 和 `kill` 只能定位本次执行及其后代，不能定位其他 case、mode、repeat 或宿主运行器。外层 process guard 仍在宿主保留批次锁和 PID 跟踪；命名空间内的 PID 1 监督内层原 process guard，保持既有退出码、60 秒残留回收和中断行为。多轮继续使用相同 session/thread ID、工作区和持久化状态，每次消息投递都重新隔离进程。

原有 mount 隔离继续生效：每次运行有独立且跨轮保留的 `/tmp`，隐藏其他运行、历史评分产物及 case 的 `evaluation` 目录。UID/GID、账户 home、网络和工具路径保持原行为，仍以当前 root 身份执行；已有的 `setpriv` 限制原样保留，不新增权限限制。需要 `unshare`、`mount`、`setpriv` 及创建 PID/mount namespace 的权限，创建失败就停止本次执行，不回退到宿主直接运行。

`commands.jsonl` 保留原始 argv 和实际包装 argv；`evidences/commands/<命令名>.pid-isolation.json` 记录宿主监督 PID、命名空间身份和真实退出码。内层 `.cleanup.json` / `.guard.json` 中的 PID 是命名空间内 PID，带 `pid_scope=pid_namespace`，不能直接用于宿主 `kill`。确认整棵执行进程树退出后，残留的 Ariadne `.interaction.lock` 归档到 `<命令名>.abandoned-locks/`，避免下一轮 PID 复用影响会话续接。

重新启动运行器后启用新隔离；正在运行的旧版效果运行器保留原四参数调用接口和 mount 隔离，不在下一轮突然切换 PID 行为。运行命令不需要额外加参数。

在希望存放批次的 shell 工作目录执行。先检查计划，不会创建批次或调用模型：

```sh
ROOT=/data00/dev_sim_benchmark
python3 -B "$ROOT/run_scripts/runner/run.py" "$ROOT/run_scripts/expers/ariadne-effectiveness-full" effect-preview --dry-run
```

正式执行时去掉 `--dry-run`。启动后会调用实际的模型和长时模拟 CI/AB/CD。**运行器不按耗时终止批次、case、单轮消息或准备命令**，任务可跨天运行。正式配置包含 25 个 case、4 种方式、`repeat=2`，共 **200 个**任务；并发上限与任务总数相互独立。

## 配置

实验目录是绝对路径，内有 `experiment.json`，必填字段为 `experiment_id`、`description`、`case_ids`、`repeat`、`trae_homes`、`modes`。`git_baseline` 默认 `true`：setup 完成后为没有 Git 仓库的工作区初始化本地基线，不推送、不调用用户提交钩子。可在实验级设为 `false` 关闭。

`modes[]` 通常只需 `id`。只有需要覆盖默认行为时才配置：

- `command`：替换适配器启动命令（argv 数组），用于指定安装位置或测试替身。Ariadne 为 CLI 前缀，CodeFlow 默认是当前 Python 与工作区 `.code_flow/run.py`。
- `trae_command`、`trae_args`：仅用于两个直接 TRAE 模式；默认用 `traex`。不在其中传凭据或覆盖权限、工作区、输出位置、会话 ID。CodeFlow 内部固定调用 `traex`，不支持这些覆盖。
- `git_baseline`：仅当某个模式与实验级值不同时，才按模式覆盖。

任务基础顺序是 **case → repeat → 运行方式**，case 和方式分别沿用 `case_ids`、`modes` 的配置顺序。例如 `repeat=2` 时，先安排 case A 的 repeat-1 全部方式，再安排 A 的 repeat-2，随后进入 case B。`--dry-run` 展示这个基础顺序；实际派发还按下面的动态优先级选择。

每当有空闲并发位，优先选择当前已有派发/运行任务的 case；其次选择已经启动过或有历史运行记录的 case；最后选择全新的 case。同级按 case 配置顺序，同一 case 内先选较小的 repeat；同一次 repeat 中，未启动的其他方式先于已启动方式的重跑，最后按方式配置顺序。续跑时会用已结束标志、已有运行结果或目录代次标记恢复“已启动”的状态，删除目录触发的重跑也参与同一套优先级，不固定放在队尾等待。

这是派发优先级，不增加完成门禁：同一 repeat 的全部方式已派发后，有空位可以继续启动下一次 repeat，不必等前一次全部完成。已经运行的任务保持执行；并发上限、CLI 调用、进程回收和评分口径沿用原规则。它只控制本地任务启动顺序，不改变模型服务端排队优先级。效果 runner 和消融 runner 各自维护同样的调度实现，不共用执行代码。

旧配置请移除 `timeout_seconds` 和 `trae_args` 中的 `--shell-tool-timeout`。批次、单轮和 CodeFlow 节点均不设执行时限；中断后的进程清理宽限与评分窗口不是执行时限。TRAE 的单次 Bash 工具仍可有自己的超时，宿主 CLI、模型请求及外部安装的工具也有独立限制；`bypass` 不关闭这些限制。

运行条件：Linux、Python 3.11+、Git 与当前安装的 `ariadne` / `traex` / `dev_sim`（按选择的模式），CodeFlow 执行器只使用 Python 标准库。使用当前宿主的 TRAE 全局配置和已登录身份；每个 repeat 独立设置 `ARIADNE_HOME`，TRAE 直接使用池子选中的 `TRAECLI_HOME`；凭据保留在该 home 中，由 TRAE 管理，不归档作证。实际运行前应确认账号、provider、各 case 的本地构建工具和时间预算。若还要求物理阻止 Agent 读取工作区外的评估材料，需要运行环境额外作只读隔离或挂载约束；目录摆放不等于读取隔离。

## 执行方式

| 模式 | 工作区依赖 | 消息执行 |
| --- | --- | --- |
| `ariadne_traex` | 将 `depends/.ariadne` 安装到每个 case 工作目录的 `.ariadne` | 无头 `ariadne start --json` 后按显式会话 ID 逐条 `submit --json`；不指定路由，由 Ariadne 自行选择。以实际终态为推进条件。同一次执行的所有消息共用安装好的 DevFlow 配置，不按轮次替换节点或路由。 |
| `traex_skill` | `.trae/skills/dev-flow` | `traex exec` 首轮、`exec resume <thread_id>` 后续。每轮 stdin 只发送原文，项目技能由 TRAE 自行发现；按 JSONL 终态事件推进。 |
| `native_traex` | `.trae/skills/dev-sim` | 同样按显式 TRAE thread ID 续接，stdin 只发送本轮原文。 |
| `code_traex` | `depends/.code_flow` | 每轮执行工作区 `.code_flow/run.py` 的固定全流程。直接接收本轮消息文件或文本，不拼历史，也不按评分配置切换路径。各节点用新 TRAE 会话，可读取同一工作区已有产物。只打印 `Logs:` 不算终态，需有与退出码一致的 `turn-result.json`。 |

两个直接 TRAE 模式和 CodeFlow 节点都用与 Ariadne 同样的 `--dangerously-bypass-approvals-and-sandbox`：虽然命令中保留 `--sandbox workspace-write`，bypass 会跳过 CLI 审批和沙箱，**不能用 cwd 当安全隔离**。只在专用可信评测环境运行，模型使用宿主运行账号权限。

两个直接 TRAE 模式的默认命令如下，`-C` 和 `-o` 在两种命令中都位于 `resume` 前；实际输入经 stdin：

```sh
traex exec --json --sandbox workspace-write --dangerously-bypass-approvals-and-sandbox \
  --skip-git-repo-check -C "$workspace" -o "$response" -
traex exec --json --sandbox workspace-write --dangerously-bypass-approvals-and-sandbox \
  --skip-git-repo-check -C "$workspace" -o "$response" resume "$thread_id" -
```

CodeFlow 外层使用 `python3 "$workspace/.code_flow/run.py" --workspace "$workspace" --task-file "$message_file"`；行内文案也可用 `--task` 或 `--task-file -` 从 stdin 传入。固定依次跑 `prepare → requirement_plan → implement → ci_test`，AB/CD 由 `requirement_plan` Agent 按有效需求在固定 `artifacts/dev-flow/requirement-plans/result.json` 写入布尔 `ab_required`、`cd_required`，编排器据此决定是否执行，不读取评分配置来决定。节点用上面无 ID 的 TRAE 命令、输出各自的 `final.md`。没有 `--mode`、节点跳过配置或跨轮会话恢复。对于只要求 Review/UT 的消息，runner 仍会进入完整 CI 节点，不为它替换流程。

CodeFlow 每个节点必须在 `artifacts/dev-flow/<节点目录>/result.json` 写入最小结果 `{"conclusion":"succeeded"}`，规划节点另需布尔 `ab_required`、`cd_required`（按有效需求填写）。仅最终回复、其他报告或打印 JSON 不算；固定文件未通过，后续阶段不会执行。执行器在调用前检查必需前置的固定结果，并将当前结果置为 `running`，节点即使复用也须重新发布本轮结果。业务门禁、报告引用、快照和工件绑定由节点核验并留存，执行器不对它们做硬校验，也不要求完整业务 Schema 或重复文件同步。详细业务信息保留在 plan.json、implementation.json、ci.json、ab.json、release.json 等主产物中。

同一个 repeat 内，Ariadne 使用 `start --json` 的顶层 `session_id`，与持久化 `session.json` 交叉核对，并验证每次 `submit --json` 的 `result.session_id` 和对应 `turn.session_id`。这是 Ariadne 产品会话 ID，不是它的子节点 TRAE thread ID。两个直接 TRAE 模式使用首轮 stdout 的 `thread.started.thread_id`，后续在相同工作目录、相同 `TRAECLI_HOME` 以显式 ID 执行 `exec resume <thread_id> -`；每轮都要回报相同 ID，并在选中的 home 中找到 `session_meta.payload.id` 一致的持久化记录。缺 ID、ID 不一致或没有终态时，运行标记为未完成，不继续投递。`evidences/turns.jsonl` 保存已确认的 ID 和来源；不会使用 `--last`。

每个 repeat 独立复制 `case_snapshot`，处理 `case.json` 的 `setups`：`copy_as_workdir` 建立工作区根目录，`copy_into_workdir` 在其根目录放入同名文件或目录（包括 `.venv`），`run_in_workdir` 才在工作目录执行 argv。所有步骤成功才开始发消息。消息文件以 UTF-8 原文读取，不按换行拆轮；Ariadne 用 `submit ... -- <原文>` 将完整消息作为一个 argv 元素提交，保留换行并防止前导 `-` 被当成选项，不经过 shell 解析。这兼容当前安装版本对管道 stdin 的误判；现有 case 的消息长度均在系统参数限制内。失败且未输出 JSON 时，错误提示包含退出码、stderr 首行和日志路径。每轮真正结束后，先保存该交付的工作区快照，再发下一条。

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
## 批次与恢复

Ariadne 的消息 `turn_id` 必须是非空字符串。效果运行兼容仅含 `result` 的旧 CLI 返回；若显式提供顶层 `command`，它必须为 `submit`。运行器与后处理按相同规则验证，缺省字段不会补写到原始返回中。

Ariadne 多轮 case 在收到有效 `waiting` 返回后继续投递下一条计划消息：返回必须标识当前会话和 turn，且本地命令已退出。记录真实 `cli_returned_at`，保留 `turn_ended_at=null`；不能把等待返回写成业务完成。若最后一条消息仍为 `waiting`，整个运行保持 `incomplete`；单消息 case 的 `waiting` 仍不算终态。其他执行方式的投递规则不变。新 Ariadne 运行在 `evidences/dispatch-policy.json` 声明此策略，并用 `cli-invocations.jsonl` 与原始 CLI 响应支撑收集、评分的投递边界校验；等待快照用 `boundary_event=cli_returned_waiting`，不补造验收截止时间。

每条外部命令退出后，监督器最多等待 **60 秒**让其本地后代进程自行退出。60 秒后仍有残留时，直接发送 **SIGKILL**，持续回收新收养的后代，直到整棵进程树退出；不先发送 SIGTERM，也不另设等待阶段。无论自然退出还是强制清理，均保留主命令原始退出码，并按真实业务终态保存交付、继续下一条消息或结束 case；强制清理成功本身不会把运行记为 `incomplete`，业务失败仍照实记录。发生强制清理时，`evidences/commands/<命令名>.cleanup.json` 保存原始退出码、等待阈值及被杀进程的 PID、命令行、cwd 等诊断，不使用 `error` 字段。批次中断或批次运行器进程消失时直接强制清理并报错；清理未完成时保留运行锁和并发名额，不提前继续投递或归档。清理成功的诊断与错误报告 `.guard.json` 分开保存，兼容仍在运行的旧版运行器。已启动的监督器不会热加载修改，后续新启动的命令使用 60 秒规则。

默认路径为启动脚本时的当前 shell 工作目录下的 `$PWD/<batch_id>`。运行器负责创建或续跑；收集器和评分器在同一目录可直接传 Batch ID。也可用 `--batch-root` 指定其他批次父目录，随后给收集器和评分器传该 batch 的绝对路径。每个运行的布局：

```text
<batch_id>/meta.json
<batch_id>/<case_id>/<mode>/repeat-1/
├── case_snapshot/           # 原始 case 定义、任务、初始材料和评估规则
├── workspace/               # 实际的工作目录
├── evidences/               # stdout/stderr、消息和终态记录、实际会话与平台证据
│   ├── delivery-snapshots/  # 评分交付当时的源码归档
│   └── collect-input.json   # 后续收集器可用的导航信息
├── result.json              # 完整或中断尝试的状态
└── finished.json            # 所有消息已投递且最后一条取得终态后才写
```

运行、收集和评分默认都在前台等待。终端打印 repeat 启动、重建、命令起止、结果与日志路径，每 30 秒打印活跃/排队/已处理数和最早的几个活跃阶段。原始 stdout/stderr 同时直接落盘，不混流刷屏。可另开终端 `tail -F <实际日志文件路径>`，例如 `evidences/commands/turn-01.stdout`。这不是执行超时。

同一批次只允许一个执行器，并检查 `meta.json` 的 PID；上一次执行器或其进程回收仍在进行时以 75 退出。新版收集器和评分器持有独立阶段锁，可与执行器处理不同运行；同一 case/mode/repeat 的执行、收集、评分使用批次 `.run-locks/` 下的互斥锁。旧版独占 `.batch.lock` 的进程仍阻止新版混用。相同 batch ID 续跑时，有 `finished.json` 的 repeat（包括 `finished_with_errors`）直接跳过；保留的失败结果计入 `errors`。未开始的会补跑；没有标志的在确认没有活跃旧进程后清理重建，从第一条消息开始，不恢复被中断的会话。启动新的执行器时，新增方式或 repeat 会补跑。工作区没有自己的 Git 仓库时不会向上使用评测仓库。

**运行期间支持删除具体一次已结束运行来触发重跑。** 执行器每 30 秒扫描本次实验已配置的 `case_id × mode × repeat`。先调整原 case 配置、消息或模板，再删除对应的整个 `<batch>/<case_id>/<mode>/repeat-N/` 目录；例如删除某 case 的 `code_traex/repeat-2/`，只会重新入队这一次运行，不会重跑该 case 的其他方式或 repeat。删除后同路径被重新创建也会识别为另一轮目录；内部 `.benchmark-generation` 标识用于区分目录，请勿单独修改。空闲并发位可用时，重新读取原 case 并归档新的 `case_snapshot`，准备新工作区、复制最新模板、从第一条消息执行。任务失败本身、修改原 case 本身、只删除日志或 `finished.json` 都不会在运行期间触发重跑。

同一运行标识在排队或执行时不会重复入队；若上一轮进程仍在清理，必须等它真正退出后才能重跑。请只删除已结束的运行目录。实验的 case、方式、repeat 范围在启动时确定，不动态增加任务范围。所有任务结束、没有待补跑任务时，执行器最后扫描一次后正常退出，不常驻监听；退出后再删除目录，需要再次启动。更新运行器代码也需要重新启动才能启用新逻辑，正在运行的旧进程不会自动加载它。

批次 `run-events.jsonl` 保存启动、结束和目录删除后重新入队事件，记录具体 case、方式、repeat 与每次执行的独立 `attempt_id`。`meta.json` 的 `planned` 是具体运行标识数，`started` 和 `new_successful/new_errors` 统计本次进程实际执行次数，`reruns` 统计动态补跑次数；最终 `successful/errors` 使用每个标识的最新结果，已被重跑替换的失败不会重复计入最终失败数。独立实验对比仍建议使用新 batch ID。

三种脚本启动本地命令时，用独立的 Linux 子进程监督器持有 batch 锁。收到 Ctrl-C / SIGTERM，或批次主进程被杀掉、意外消失，监督器会向本机子进程发 TERM，必要时发 KILL，并回收重新归属到它的后代，包括另开会话的 Ariadne/TraeX 子进程。收到 Ctrl-C/SIGTERM 时终端会打印收到的信号、停止批次和开始清理的信息。主脚本最多等待监督器退出 30 秒，再记录已退出或仍在清理；这是中断后的等待，不是任务超时。若清理仍未完成，监督器继续持锁，后续执行不会覆盖旧工作区。该机制不撤销外部平台已提交的任务，也不能保证在监督器自身被强杀或整机退出时继续清理。不要在不可靠支持 `flock` 的跨主机共享目录中并发执行同一 batch。

会话归档按 repeat 的独立目录提取，不从全局历史猜 `latest`。源码归档的 `archive_tree_sha256` 是同一归档内容的指纹，不代替候选编译时声明的 `source_snapshot`；收集阶段仍需关联原始快照和工件。运行结束后，单独调用[批次证据收集器](../collector/README.md)生成 `collection/collected.json`；执行器不自动调用收集或评分 Agent。

本地替身测试：

```sh
python3 -B -m unittest discover -s run_scripts/runner -v
```
