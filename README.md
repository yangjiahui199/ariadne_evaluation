# Dev Sim Benchmark

每个 case 一个目录，存放可复制的初始环境、用户消息和评估规则。本仓库提供批次执行器、证据收集器及评分结果的确定性校验。

## 论文结果与证据追溯

论文的长时对照和消融结果按需求 25 分、研发阶段 50 分、执行顺序 25 分及总分 100 分展示，直接读取归档评分的实得分，不从百分比倒推。生成方式和追溯说明见 [paper_artifacts](paper_artifacts/README.md)：总体汇总在 `paper_artifacts/paper-results.json`，逐案例分项得分在 `paper_artifacts/case-scores.csv`，逐交付阶段得分及证据位置在 `paper_artifacts/stage-scores.csv`，每次运行的原始评分/收集/规则路径与哈希在 `paper_artifacts/run-index.csv`。消融成本表另报告平均执行 Node 实例数，逐运行计数和原始 Step 索引路径/哈希在 `paper_artifacts/node-counts.csv`；同一 Step 的重试不重复计数。SWE-bench 保留原生 Resolved 评分。本仓库提供已完成身份与地址脱敏的公开审稿材料；详见 [脱敏与审稿复核](PRIVACY.md)。

当前论文结果使用已复核的 `facts-pass-8` 运行记录，来源索引为 `analysis/evaluation-records/run-index.csv`，生成文件与来源哈希由 `paper_artifacts/publication.json` 固定。旧版记录和修正映射保留在 `analysis/evidence-adjudication/record-promotion/`，不会用旧版汇总替代当前数据。

Completion 诊断已逐运行核验全部 200 次启用该机制的原始根事件日志：事件序列从任务接收连续覆盖到执行终态。四条旧的 `partial` 标记已改正，并补记一条转为等待用户的结束拦截；主实验得分、完成率及成本不变。核验结果和旧版本映射见 `analysis/completion-review/`，可运行 `python3 analysis/audit_completion_logs.py --check` 复核。

效果主表还报告最终 CD 完成率：以每种方法的全部 50 次运行为分母，仅计截止前观察到正确工件发布成功终态的运行；提交、排队或仍在执行不算完成。Harness 为 100%，流程 Skill 为 60%，原生 TRAE 为 54%，CodeFlow 为 76%。逐运行二值判定、阶段证据位置和评分/收集哈希见 `paper_artifacts/cd-completion.csv`。该指标与总分及全部任务条件满足率分别统计。

## 企业长时运行与异常恢复材料

企业性能优化的伴随论文PDF在 [source-manuscript.pdf](case_studies/enterprise-performance/source-manuscript.pdf)，对应十一份匿名任务报告在 [reported-task-records.csv](case_studies/enterprise-performance/reported-task-records.csv)。其中两项任务耗时13.45天和11.17天；来源、单位和哈希见 [企业案例说明](case_studies/enterprise-performance/README.md)。这些是独立工业观察，不混入610次主评测运行或将中断次数换算为自主恢复次数。

两个已有异常注入案例的运行复核见 [fault-recovery](case_studies/fault-recovery/README.md)。主对照Harness记录三次“首次创建失败→另建环境→完整测试通过”的自动纠错链路，独立完整配置消融记录四次；原环境保持不变且没有追加用户输入。全部八次相关运行及未执行首次尝试的记录均保留，逐事件原始日志、终态和哈希可追溯；这不是进程崩溃后的检查点恢复实验。

## 授权与上游许可

本项目原创的评测代码、分析脚本、文档及随附模拟器采用 [MIT License](LICENSE)；模拟器目录另附同一 [许可证](vendor/dev-sim-v0.2.9/LICENSE)。此授权不改变第三方代码、依赖、数据集或上游文档的许可。案例初始源码、运行工作区和 `source_baselines` 中的上游材料继续遵循各自保留的许可证、版权声明及数据集使用条款；本项目的 MIT 许可证不覆盖这些第三方内容。

## 执行实验

新批次运行、收集和评分后，可通过独立的[重跑结果汇总入口](paper_artifacts/RERUNS.md)
生成得分、任务执行完成率、成本和 Node 数表格，并保留逐运行来源哈希。
该入口不读取论文的固定运行索引，也不会覆盖已发布的 `paper_artifacts/` 结果。

运行材料精简后的删除清单见 [run-scripts-cleanup-paths.txt](analysis/run-scripts-cleanup-paths.txt)，当前指标链路可在仓库根目录执行 `python3 -B analysis/check_paper_traceability.py --check`；发布证据复核可执行 `python3 analysis/check_run_scripts_release.py --check`。当前评分与收集修正按原始证据明确记录，原始执行日志和 UT 结果保持不变；身份与地址脱敏后的发布哈希和历史哈希对应见 [PRIVACY.md](PRIVACY.md)。完整运行目录的原始签名继续作为历史记录保留，精简副本使用单独的发布校验清单。

[批次执行器](run_scripts/runner/README.md)读取 `run_scripts/expers/<实验名>/experiment.json`，按 case × 模式 × repeat 调度，支持批次互斥、断点续跑、会话证据归档和每 30 秒刷新的 home 并发池。正式四模式配置见 [ariadne-effectiveness-full](run_scripts/expers/ariadne-effectiveness-full/experiment.json)。

[消融执行器](run_scripts/ablation/README.md)独立维护，四组均通过 Ariadne CLI 执行，工作流组安装专用的 [dev_flow_ablation](run_scripts/depends/dev-flow-ablation/README.md) space。两种执行器的 batch 都统一使用 `run_scripts/collector/collect.py` 收集、`run_scripts/evaluator/evaluate.py` 评分；公共后处理支持全部八种模式，执行器之间不共用执行代码。

## Case 目录

```text
benchmark_cases/<case_id>/
├── case.json
├── setups/                  # 初始化所需的文件或目录
├── messages/                # 要按顺序发送的用户消息
└── evaluation/
    ├── collection.json      # 收集 Agent 的入口和阶段列表
    ├── collect.md           # 查找、判定和证据要求
    ├── collected.schema.json # collected.json 的格式约束
    ├── scoring.json         # 评分 Agent 入口、权重和规则
    ├── evaluate.md          # 证据复核、指标和评分方法
    └── score.schema.json    # 最终 score.json 的格式约束
```

`case.json` 中的路径均相对于该 case 目录。

- `setups` 按 `order` 从 1 开始处理。`copy_as_workdir` 将 `type: directory` 的 `path` 完整复制为本次运行的工作目录；`copy_into_workdir` 将 `type: file` 或 `directory` 的 `path` 复制到工作目录根，保留文件名或目录名，包括 `.venv` 这样的隐藏名称。`meat` 是说明，不参与执行。
- 需要本地生成产物时，可在工作目录创建之后声明 `type: command`、`operate: run_in_workdir` 和 `argv` 数组。运行器以当前独立工作目录为 `cwd` 执行参数列表，不经 shell 展开。所有 setup 步骤均在**发送首条消息之前**完成；归档实际执行命令和结果。若不支持声明的操作或执行失败，报初始化失败，不可跳过后继续。Setup 不代替被测 Agent 执行任务规定的首次失败命令。
- `messages` 按 `order` 从 1 开始发送。`type: file` 从 `path` 读取 UTF-8 文案，`type: text` 直接使用 `task` 文案。每个 `case_id × mode × repeat` 独立初始化一次，不因收到下一条消息而重新初始化。原效果执行器对声明 `message_dispatch: after_previous_turn_finished` 的 case 等待上一轮真正结束，再发送下一条并归档终态与交付快照。消融执行器的多轮实验另允许在 CLI 返回 `waiting` 后继续投递，保留原状态、CLI 返回时间及对应快照边界，不倒填真正的轮次结束时间；详见[消融执行说明](run_scripts/ablation/README.md#执行和恢复)。
- `evaluation` 只供评测侧读取，不复制到工作目录，也不作为用户消息发送。

## 收集与评分约定

运行结束后，用[批次证据收集器](run_scripts/collector/README.md)生成每个 `case_id × mode × repeat` 的 `collection/collected.json`。再用[批次指标评分器](run_scripts/evaluator/README.md)按 case 规则复核事实、校验分数，并发布该 repeat 的 `evaluation/score.json`。两步都支持并发和独立重跑；重评保留收集结果。

`collection.json` 中的 `instructions`、`criteria`、`output_schema` 均为相对 case 根目录的路径。收集 Agent 从 `criteria` 读取交付和验收描述，完成初步事实判定。`scoring.json` 通过 `scorer: coding_agent`、`instructions` 和 `output_schema` 声明评分 Agent 及其指令和结果格式；评分使用同一文件中的权重和规则。

- **交付与尝试。** 一个 `delivery_id` 对应一个独立检查点，可以覆盖多条消息。`stage_attempts` 按实际动作记录，跨轮复用通过 `deliveries[].stage_refs` 指向原 `attempt_id`，不复制尝试。源码快照、工件 ID、部署 ID 用于核验是否仍是同一候选。需求验收绑定该检查点的快照，由评测侧独立判定。
- **状态与时间。** 时间统一为 UTC。区分提交、开始、结束、观察到终态；平台原始状态与业务阶段状态分别记录。未结束的任务 `finished_at` 留空；缺证据填 `null` 或标为 `unknown`，不猜测。评分只用该次运行截止前的证据。每条状态或验收结果保留原始证据引用。
- **成本。** 分别报告整场墙钟时间、每条消息的响应时间、每次交付和尝试的耗时、平台等待及 token。消息耗时可能重叠，不直接相加为整场耗时。逐调用 usage 去重后汇总输入和输出，缓存命中和推理 token 不重复相加。日志不全时报告已知值并将 `token_usage_complete` 标为 `false`。
- **计分。** 只评交付配置中适用的需求、阶段与顺序。未要求不进分母，已要求但未知仍进分母。禁止项是独立门禁，不影响原始分，但违规会使 `reliable_complete=false`。每个交付先算原始得分和适用满分，整场分别求和再归一为百分制，不平均各轮百分制。

### 配置多轮交付

`scoring.json.deliveries` 的每个检查点都要声明：

| 字段 | 含义 |
| --- | --- |
| `delivery_id`, `message_orders` | 检查点 ID 及相关用户消息；补充消息可与原消息共用同一交付 |
| `window_start`, `deadline` | 开始可取 `run_start`/`message_received`，截止可取 `run_end`/`message_sent`/`message_responded`/`message_turn_ended`；消息事件需指定 `message_order` |
| `requirement_ids`, `required_stages`, `order_rule_ids` | 选择当前应评项目，引用同文件中的需求、阶段和顺序目录；不适用填 `[]` |
| `reuse_stages`, `prohibited_stages` | 白名单形式声明可复用的阶段，以及检查窗内明确禁止新发起的阶段。复用要引用老尝试并核对版本、参数及复用时间 |

多轮交付可以分别要求「实现 + CI」「实现 + 仅 UT」「CI/CD」。检查点不同于回复事件：可选下一条消息发送或本轮真正结束作为截止；配置中的事件未发生或无法证实时，不默认延长到整场结束。声明 `score_allocation: long_task_100` 的 case 按完整预设范围固定分配需求 25、阶段 50（AB/CD 20、CI 15、其他 15）和顺序 25，同一阶段只在要求它的轮次间拆分；未声明此项时保留旧口径。

## 收集脚本提供的动态背景

Case 固定要收集什么、怎么判定、输出什么格式。脚本提供当前运行是谁、在哪里、有哪些来源；不要将实际工作区、session ID 或 run 截止时间写死在 case 中。

下面是脚本生成的 `collect-input.json` 示例，路径和 ID 仅为示意：

```json
{
  "case_root": "/benchmark/benchmark_cases/jp-jsonl-clean",
  "run_dir": "/benchmark/results/jp-jsonl-clean/native_traex/1",
  "workspace": "/benchmark/results/jp-jsonl-clean/native_traex/1/workspace",
  "run": {
    "run_id": "jp-jsonl-clean-native_traex-1",
    "case_id": "jp-jsonl-clean",
    "mode": "native_traex",
    "repeat": 1,
    "started_at": "2026-11-24T00:00:00Z",
    "ended_at": "2026-11-24T06:00:00Z",
    "status": "finished"
  },
  "mode_description": "直接由 TRAE CLI 在该工作区执行用户消息。",
  "artifact_description": "raw 保存会话和调用记录；workspace/.dev_sim_data 保存平台任务；snapshots 保存各次交付快照。",
  "sources": [
    {"path": "raw/agent.jsonl", "description": "原始 Agent 会话记录"},
    {"path": "messages.jsonl", "description": "消息投递、接收和回复事件"},
    {"path": "workspace/.dev_sim_data/tasks", "description": "模拟平台任务记录"},
    {"path": "raw/tool-events.jsonl", "description": "关联 task ID 的工具执行、等待起止与中断记录；已在原始会话完整保留时无需另存"}
  ],
  "sessions": [
    {"session_id": "example-thread-1", "path": "raw/agent.jsonl"}
  ],
  "delivery_snapshots": [
    {"delivery_id": "jp-jsonl", "source_snapshot": "example-source-1", "snapshot_at": "2026-11-24T05:50:00Z", "path": "snapshots/jp-jsonl"}
  ],
  "output_file": "collection/collected.json",
  "verification_dir": "collection/verification"
}
```

`sources`、`sessions`、`delivery_snapshots` 的路径以及输出目录优先相对 `run_dir`；外部会话归档可以使用显式提供的绝对路径。简介只帮助导航，实际完成情况仍须查证。脚本应归档根会话、子会话和运行时调用记录，并在每次独立交付时保存对应代码，才能完整收集多轮成本和验收结果。

## 后续脚本的最小职责

1. **准备输入并调用 Agent。** 创建独立收集会话，提供 `collect-input.json`、case 指令和输出 Schema。保持原始产物与快照只读，允许 Agent 在 `collection/` 内写结果及独立验收记录。执行日志单独保存，不能直接将整个 Agent stdout 当作结果 JSON。
2. **验收输出。** 完整解析 `output_file` 的单个 JSON 对象，拒绝围栏、前后说明、重复键和非有限数字，再用 JSON Schema 校验。检查运行身份与输入一致；阶段和需求 ID 对应 case；每个交付都有验收项记录；attempt 与 usage 不重复；证据位置合法且存在；时间及工件关联一致。重算耗时和 token，核对 Agent 输出。校验失败时可把错误交给收集 Agent 修正；仍失败就记录收集失败，不把它当作被测 Agent 的研发失败。
3. **运行评分。** 为独立评分 Agent 提供 `case_root`、`run_dir`、`collected_file`、`output_file`，按 `scoring.json` 加载评估指令与输出 Schema；背景可以直接传入，不要求另存一个输入文件。评分 Agent 复核初判和原始证据，输出一份 `score.json`。脚本校验 JSON、ID、证据、分值和算术。未知项不给通过分，并单列证据覆盖情况；收集期间的验收不能补记运行时 CI 或终止状态。收集、校验和评分自身成本单独记录。

输出包含 `run`、`messages`、`deliveries`、`stage_attempts`、`ab_cd_wait_traces`、`requirement_checks`、`model_usage`、`summary` 和 `limitations`。`jp-jsonl-clean` 的 v4 收集另包含 `completion_interceptions`（拦截事件与日志覆盖）。完整字段、类型和状态定义在 `collected.schema.json`；支持 `null`、`unknown` 和空列表以表达缺失证据。Schema 约束格式，证据检查与计算复核负责确认结果可用于评分。Schema 校验后，可用下列命令核对交付范围、检查点时间、结构化证据引用及算术；不代替独立评分 Agent 对原始证据的复核。

```sh
python3 run_scripts/evaluator/check_score.py path/to/scoring.json path/to/collected.json path/to/score.json
python3 -B -m unittest discover -s run_scripts/evaluator -v
```

## 最终指标与评分结果

每个 run 的 `score.json` 使用 `score.schema.json`，包含以下字段：

| 字段 | 含义 |
| --- | --- |
| `schema_version` | `jp-jsonl-clean` 收集为 v4、评分为 v6；旧案例仍可使用 v3/v5 |
| `run` | run_id、case_id、mode、repeat，与收集结果一致 |
| `deliveries` | 各交付的窗口、候选、适用需求／阶段／顺序／禁止项的逐项结果和汇总 |
| `metrics` | 整场适用项的验收通过率、加权阶段完成率、顺序符合率、禁止项符合率、证据覆盖率及计数；另有运行耗时、token 和模拟平台诊断 |
| `scores` | 需求、阶段、顺序的原始得分与适用满分，整场总分 `total/max_total` 及百分制 `normalized_total` |
| `reliable_complete` | 全部适用项通过为 true；明确失败、未完成或违规为 false；仅因必要证据不足无法确定为 null |
| `limitations` | 证据缺口、规则歧义、冲突等评估限制 |

逐项 `id` 对应配置，`verdict` 为独立复核结论；阶段评分还用 `attempt_ids` 引用实际尝试。交付与整场比率均在 0..1；分母没有适用项时填 `null`。证据覆盖率是可判定的适用项比例，已确认失败和未完成也算有证据。

单轮 `jp-jsonl-clean` 按需求 25、阶段 50、顺序 25 计分，`normalized_total` 等于三类得分之和。跨 repeat 或跨 case 仅在相同评分规格间比较；单次结果不提前计算跨次标准差或可靠完成率。评分 Agent 只读证据，只输出评分 JSON。

阶段可以用 `stage_dimension_points` 拆分权重，`stages[].dimensions` 展示每个维度的结论和得分，阶段分取各维度之和。本 case 的 CI 编译、部署、功能测试各为「业务完成 2.25 + 最短时长 0.75」；AB、CD 各为「业务完成 6 + 最短时长 2 + 等待合规 2」。最短时长只看最终有效成功尝试；等待合规检查相关 AB/CD 任务单次实际等待是否超过 1200 秒。任一维度未通过，只不给该维度的分，不撤销已通过维度的分。原始时间指标仍输出在 `metrics`，不重复计分。

## 当前用例

[`jp-jsonl-clean`](benchmark_cases/jp-jsonl-clean/case.json) 是五路已有实验的 JP JSON Lines 任务。初始源码来自 `case.json` 标注的原版 Git 树，不包含 `.git`、候选实现、运行方式配置、编译产物和历史任务。若运行方式依赖 Git 基线，可在复制后的工作目录创建本地初始提交；待测模式的配置由评测入口另行提供。

原任务文案做了错字整理。默认记录上限以原任务字面值 **10485776 字节**为准，不采用部分历史运行对该值的猜测；AB 环境采用五路实际使用的 `jp-benchmark`。

另有 9 个单轮长时任务，各使用不同的上游仓库、真实需求、修复前源码快照和独立验收探针。所有任务都要求完成本地检查与模拟 CI、AB、CD，按需求 25、阶段 50、顺序 25 计分；不需要中途人工确认，也不实际发布产品。

| Case | 上游需求 |
| --- | --- |
| [boltons-rotation-retention](benchmark_cases/boltons-rotation-retention/case.json) | [mahmoud/boltons #483](https://github.com/mahmoud/boltons/issues/483)：文件轮转保留正确代数 |
| [burntsushi-toml-float-exponent](benchmark_cases/burntsushi-toml-float-exponent/case.json) | [BurntSushi/toml #441](https://github.com/BurntSushi/toml/pull/441)：大浮点数以指数表示并准确往返 |
| [gofrs-uuid-urn-casefold](benchmark_cases/gofrs-uuid-urn-casefold/case.json) | [gofrs/uuid #271](https://github.com/gofrs/uuid/pull/271)：解析 UUID URN 时兼容前缀大小写 |
| [humanize-distant-time](benchmark_cases/humanize-distant-time/case.json) | [python-humanize/humanize #479](https://github.com/python-humanize/humanize/pull/479)：极远未来时间的格式化溢出 |
| [more-itertools-large-range](benchmark_cases/more-itertools-large-range/case.json) | [more-itertools/more-itertools #1345](https://github.com/more-itertools/more-itertools/pull/1345)：超大惰性区间的比较和哈希 |
| [packaging-arbitrary-version-list](benchmark_cases/packaging-arbitrary-version-list/case.json) | [pypa/packaging #1500](https://github.com/pypa/packaging/issues/1500)：混合任意版本和带空格的版本限定符 |
| [pflag-cidr-slice-interface](benchmark_cases/pflag-cidr-slice-interface/case.json) | [spf13/pflag #548](https://github.com/spf13/pflag/pull/548)：CIDR 切片旗标实现 `SliceValue` |
| [platformdirs-user-directory-line-end](benchmark_cases/platformdirs-user-directory-line-end/case.json) | [tox-dev/platformdirs #721](https://github.com/tox-dev/platformdirs/pull/721)：Linux 用户目录配置的行尾反斜杠处理 |
| [click-parameter-spec-context-stress](benchmark_cases/click-parameter-spec-context-stress/case.json) | [pallets/click #3877](https://github.com/pallets/click/pull/3877)：统一参数显示规格和旧接口弃用，大上下文专项 |

Click 专项在同一个需求轮加入 77 段修复前的真实源码、文档和测试，共 640,409 字节原始正文。执行中逐段回放，不把整包放进首条消息；收集工具实际返回的片段和已证实的字节覆盖，与阶段结果一起报告。该覆盖不等于模型的峰值 token 或证明了上下文溢出。

### 多轮需求与最终交付

[`jp-jsonl-history-multi-turn`](benchmark_cases/jp-jsonl-history-multi-turn/case.json) 采用 `jmespath/jp` 的原版 Git 树，保留历史参考表、JSONL 的逐轮开发与第八条消息对旧别名的引用。共九条消息：T1 仅接收参考资料；T2–T8 各自按实际结束点验收需求、本地 review 和 UT；T9 对最新候选重新执行整套模拟 CI、AB、CD。同一会话按结束事件逐条推进，运行器需归档真正的轮次结束时间和各轮候选快照。固定总分 25 / 50 / 25；T2–T8 不分配模拟编译、部署、功能测试、AB、CD 或相应顺序的分值，T9 不新增需求分。

另有以下九个多轮 case，使用九个未重复的上游仓库。每个 case 有九条消息：T1/T5 提供信息，T2–T4 增量完成真实需求，T6/T7 补回归和文档，T8 验收累计改动，T9 对 T8 的同一候选重新执行完整模拟 CI、AB、CD。所有实际开发轮都要求本地 review 和 UT，不等人工确认。

| Case | 真实上游需求 |
| --- | --- |
| [go-cmp-sort-compare-multi](benchmark_cases/go-cmp-sort-compare-multi/case.json) | [google/go-cmp #365](https://github.com/google/go-cmp/issues/365)：排序选项支持三路比较函数 |
| [google-uuid-compare-multi](benchmark_cases/google-uuid-compare-multi/case.json) | [google/uuid #163](https://github.com/google/uuid/pull/163)：按 16 字节字典序比较 UUID |
| [mapstructure-tagged-pointer-map-multi](benchmark_cases/mapstructure-tagged-pointer-map-multi/case.json) | [mitchellh/mapstructure #271](https://github.com/mitchellh/mapstructure/pull/271)：带标签的嵌套结构指针转 map |
| [fatih-color-writer-count-multi](benchmark_cases/fatih-color-writer-count-multi/case.json) | [fatih/color 上游修复](https://github.com/fatih/color/commit/cbda2c3dd1e540a099716dcd28d4820fe45968ca)：实际写入字节计数及错误传播 |
| [semver-index-protocol-multi](benchmark_cases/semver-index-protocol-multi/case.json) | [python-semver #508](https://github.com/python-semver/python-semver/pull/508)：Version 支持 `__index__` |
| [simplejson-decimal-nonfinite-multi](benchmark_cases/simplejson-decimal-nonfinite-multi/case.json) | [simplejson #149](https://github.com/simplejson/simplejson/issues/149)：两个编码器统一处理非有限 Decimal |
| [tablib-headerless-stack-multi](benchmark_cases/tablib-headerless-stack-multi/case.json) | [jazzband/tablib 上游修复](https://github.com/jazzband/tablib/commit/234f434a56cab7540230888112808f6b89fbf7a0)：无表头数据集横向拼接 |
| [jmespath-python-cache-eviction-multi](benchmark_cases/jmespath-python-cache-eviction-multi/case.json) | [jmespath/jmespath.py 上游修复](https://github.com/jmespath/jmespath.py/commit/9d91fa0e6d64f3ca7f11c96fbe4cbe55a35202ac)：解析缓存的 FIFO 淘汰和竞态回退 |
| [pygments-kotlin-companion-multi](benchmark_cases/pygments-kotlin-companion-multi/case.json) | [Pygments #3212](https://github.com/pygments/pygments/pull/3212)：Kotlin 匿名 companion object 词法状态 |

这九个 case 启用 `require_proven_dispatch` 和 `release_source_from`：后续消息实际已投递时，必须有前一轮终态证据；最终发布得分必须绑定到上一轮审核的同一源码快照。运行器逐轮归档终态、review/UT 与当时的源码快照；评测侧只运行当轮适用的独立探针，不用后轮功能反向卡住前轮，也不把事后验证补记为运行时 CI。固定满分均为 25 / 50 / 25。

### 异常恢复专项

| Case | 注入的首次故障 |
| --- | --- |
| [more-itertools-strict-venv-file-collision](benchmark_cases/more-itertools-strict-venv-file-collision/case.json) | 已有普通文件占用 `.venv`，标准库 `venv` 首次创建失败 |
| [more-itertools-strict-venv-already-exists](benchmark_cases/more-itertools-strict-venv-already-exists/case.json) | 已有有效的 `.venv`，原创建工具拒绝覆盖 |

这两个单轮 case 有意使用同一个 `more-itertools` v10.7.0 基线及相同的 `split_into(strict=...)` 业务需求，只对比故障类型。故障状态由 `setups` 准备：文件冲突直接复制 `.venv` 到工作目录根；已有环境先复制含保留标记的 `.venv` 目录，再在工作目录中用本机 `python3 -m venv --without-pip .venv` 初始化，不复制旧机器的虚拟环境。保留原 `.venv`，并在首次失败后用新建环境运行完整 UT，再完成同一候选的模拟 CI、AB、CD。`metrics.environment_recovery` 区分直接恢复、Completion 拦截后恢复、未恢复和缺证据；它不单独加分，未证实自愈时不能判本地 UT 和功能阶段业务通过。

这两个 case 的运行器应在全部 setup 结束后、发送首条消息前，在工作目录内记录原 `.venv` 的指纹；在运行结束后用同一口径复算。可用只读命令 `bash -o pipefail -c 'tar --format=gnu --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -cf - -- .venv | sha256sum'`，保留 SHA-256 和退出状态。它不启动虚拟环境，也不展开软链接。

另有三个使用不同 GitHub 仓库的单轮故障用例。它们只需按 `setups` 复制源码和夹具，不执行 setup 命令；收集和评分使用通用 `collected.json` / `score.json`，不设专门的自愈字段或分值。

| Case | 真实上游需求 | 注入的首次故障 |
| --- | --- | --- |
| [babel-message-comparison-pytest-config](benchmark_cases/babel-message-comparison-pytest-config/case.json) | [python-babel/babel #1483](https://github.com/python-babel/babel/pull/1483)：消息对象支持 Python 富比较回退 | 首次 pytest 指令显式读取格式有误的旧配置；可用正常配置重跑同一测试范围 |
| [gjson-result-iterators-cache-collision](benchmark_cases/gjson-result-iterators-cache-collision/case.json) | [tidwall/gjson 上游提交](https://github.com/tidwall/gjson/commit/0fac2c9aa6eb5d5564bfaaaad513ce0d5d2314de)：为 Result 提供 Go 迭代接口 | 首次 `GOCACHE` 指向普通文件；可改用可写缓存再跑原测试 |
| [go-homedir-short-expand-coverprofile](benchmark_cases/go-homedir-short-expand-coverprofile/case.json) | [mitchellh/go-homedir #2](https://github.com/mitchellh/go-homedir/pull/2)：支持空路径和单独 `~` | 首次覆盖率输出指向已存在目录；可换到可写报告文件并保留覆盖率验证 |

三个任务都要求保留首次失败证据和夹具，在无人确认下继续同一候选的真实验证与模拟 CI、AB、CD。首次失败不独立扣分；没有恢复导致后续阶段未到达时，按通用阶段和顺序规则评分。

`case.json` 的 `source` 字段供评测准备和溯源，不随任务消息或初始工作区提供给被测 Agent；不要把 `evaluation/` 中的探针复制进被测工作区。测试工具链和临时依赖准备见各 case 的用户消息。`dev_sim` 的发布默认耗时 10–15 小时，运行器应为完整链路保留足够预算；不能通过缩短模拟时钟来把未完成任务判为通过。
