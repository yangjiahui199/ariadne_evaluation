# 批次指标评分

## 归档证据复核

`analysis/review_score_consistency.py --check` 只复核本地归档，不调用模型或重跑任务。
首轮修正层位于 `analysis/score-review/`。后续已核实裁定 `analysis/evidence-adjudication/facts-pass-8/` 已写回对应运行的 `collection/collected.json` 和 `evaluation/score.json`；每份变更前记录和成功标志原样保存在 `analysis/evidence-adjudication/record-promotion/originals/`，规则及原始运行日志不变。
对修正层运行 `check_score.py CONFIG COLLECTED REVIEWED_SCORE --review-native-duration`，
会重新读取原始平台查询，允许已证实的实际耗时或“实际耗时下界＋同一任务成功终态”
证明最短时长。缺少精确耗时时诊断值仍为 `null`/`unknown`，不伪造结束时间。
未加该选项时保留原来的时间端点检查。等待、阶段证据、窗口、权重和复用规则不放宽。
此复核层及修正汇总尚未推送至已发布的原版本。

当前本地记录的只读复核入口为 `python3 -B analysis/promote_evaluation_records.py`，覆盖400组实际收集/评分、Schema、确定性评分、成功标志的输出哈希与来源、历史版本及当前索引。成功标志中的 `evidence_adjudication` 表明离线原始证据裁定，不代表重新运行或任务成功；旧模型会话、时间和检查器来源仍保留，当前复核检查器单独标注。当前结果入口为 `analysis/evaluation-records/`，论文产物暂不更新。

这是效果对比 runner 和消融 runner 共用的唯一评分入口，支持全部八种模式。两类运行都从各自 `case_snapshot` 读取相同口径的 case 规则，统一使用本目录的 `check_score.py`；两个 runner 的执行代码仍独立维护。

启动执行器和[收集器](../collector/README.md)后，可以另开终端在 batch 的父目录启动评分器；也可以等收集结束后再启动：

```sh
ROOT=/data00/dev_sim_benchmark
python3 -m pip install -r "$ROOT/run_scripts/evaluator/requirements.txt"
python3 -B "$ROOT/run_scripts/evaluator/evaluate.py" demo-01 --concurrency 4
```

第一个参数可以是 Batch ID（从当前 shell 工作目录寻找 `$PWD/<batch_id>`），也可以是 **batch 目录本身的绝对路径**。目录须已存在并包含匹配的 `meta.json`。`--concurrency` 是同时评分的 repeat 数，默认 4，不设执行超时。使用已登录的 `traex`，也可用 `--trae-command /绝对路径/traex` 指定入口。新版三个脚本分别持有阶段锁，可以处理不同运行；同一个 case/mode/repeat 共用批次 `.run-locks/` 下的锁，避免读取正在重跑或重收的结果。旧版独占批次锁的进程仍会阻止新版启动。

可通过 `--model <MODEL1,MODEL2,...>`（或 `-m`）按顺序指定评分模型，例如：

```sh
python3 -B /data00/dev_sim_benchmark/run_scripts/evaluator/evaluate.py \
  /data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full \
  --concurrency 4 --model GPT-6.1-Sol,Seed-Evolving
```

每个 repeat 从列表第一个模型开始，当前模型传给首轮 `traex exec --model <MODEL>` 和自动修正的 `traex exec resume <thread_id> --model <MODEL>`。支持逗号两侧空格，空模型项会报错。模型名称和可用性由 CLI 校验；不传模型时使用 CLI 默认配置。收集和评分可指定不同模型列表。

每次 exec 连续 **30 分钟没有任何 stdout/stderr 新增输出**时，终止该执行，通过监督器 TERM/KILL 并回收全部本地子进程；清理未完成时保持运行锁和并发名额。确认清理完成后，删除该 repeat 的整个 `evaluation/`，按列表顺序换下一个模型，用新会话从头评分；最后一个模型也超时则回到第一个，持续循环。自动修正阶段超时也会清空目录并从首轮重新开始。单个模型或默认配置超时则重试同一模型。JSONL 状态事件也算输出，脚本自身的心跳不算；每次新增输出都重新计时，整项总耗时不限。

轮换记录保留在批次 `postprocess-events.jsonl` 的 `score.model_rotated` 事件和终端进度中，包含前后模型和无输出时长。已收集的 `collection/` 和原始运行材料保留。轮换前核验运行、收集输入和目录代次，目录被替换或输入改变时停止旧尝试。Ctrl-C/SIGTERM 中止运行并回收子进程。自动轮换由无输出超时触发，其他执行或校验错误仍按原失败流程处理。

更换模型不会自动覆盖已有有效评分结果；需要重评时加 `--force`。

- 对已结束并归档且成功收集的 repeat 评分，包括没有 `finished.json`、但有实际结束记录和归档的 `incomplete` / 失败运行；与收集器共用运行资格和身份校验。读取该 repeat 的 `collection/collected.json`，核对成功标志的摘要、run 身份和收集 Schema。评分规则从 `case_snapshot/case.json` 的 `evaluation.scoring` 读取，再按其中的 Markdown、权重与输出 Schema 执行。执行失败不自动整场清零：已通过项按原规则得分，未完成和证据不足分开标记，配额不因实际执行结果重新分配。
- 评分 Agent 使用 `evaluation/work/` 作为可写工作目录；读取同一次运行的原始证据和已保存的独立验收记录，不重新跑被测任务或验收。脚本对 Agent 输出执行 JSON Schema 和 `run_scripts/evaluator/check_score.py` 的确定性校验，再发布结果。不把缺失或无效输入当成零分。TRAE 使用 `--dangerously-bypass-approvals-and-sandbox`，跳过审批和沙箱；工作目录不是权限边界，只在专用可信评测环境运行。
- 默认只跳过仍有效的 `evaluation/success.json`：评分文件摘要、当前收集结果及评分规则须匹配。缺标志、结果损坏、重新收集、规则或评分校验器变更时，下一次评分会重建 `evaluation/`。`--force` 对每一轮输入强制重评一次，不会每次扫描重复执行。**两种重评都在旧进程回收后只清空 `evaluation/`，不删除 `collection/`、原始证据或 case 快照。**
- 前台打印进度、当前命令日志路径和每 30 秒的心跳；详细日志可用 `tail -F` 查看。中断和主进程退出共享[本机子进程回收机制](../runner/README.md#批次与恢复)。

**动态重评的删除目标是具体运行下面的子目录**：`<batch>/<case>/<mode>/repeat-N/evaluation/`。评分器运行期间删除这个目录，只会重评这一项，不会删除或重收 `collection/`，也不会重跑执行或影响其他方式/repeat。它每 30 秒发现新完成的收集；删除 `collection/` 后等待收集器补收，新收集结果到达后自动重评。删除整个运行目录时，等待执行器重跑并重新收集后才评分。

评分任务排队或运行时不会重复入队；发布前重新核对输入及目录仍属于本轮，收集变化时丢弃旧候选，不把旧分数写入新目录。失败不无限自动重试；删除评分子目录或更新输入后补做。仅删除评分文件或成功标志，不作为子目录删除触发；重新启动时仍按原有有效性检查处理损坏结果。

消融模式在评分前使用与收集器同一份 `collector/run_support.py` 校验消融证据。支持有效终态响应后异常退出的失败运行，不将退出错误改写为成功；没有有效终态、ID 不匹配或参数被拒绝时不会据此放行。普通效果模式不增加消融专有约束。已验证的旧收集/评分结果仍按原有摘要和输入签名规则检查，不能用新证据倒填旧交付。

评分器在执行器或收集器仍运行时继续监听，等待新结果。上游都退出、当前任务处理完后正常退出，不永久监听；脚本代码更新需要重新启动生效。 内部 `.benchmark-generation` 标识用于区分被删除、重建的目录，请勿单独修改。末行统计使用每次运行的最新结果，另有 `started`、`requeued` 次数；批次 `postprocess-events.jsonl` 保存尝试记录。收集事实校验、评分规则和算术校验仍按 case 原有要求执行。

```text
repeat-N/evaluation/
├── evaluate-input.json  # 本次评分入口和输入摘要
├── agent.stdout / .stderr   # 首轮 Agent JSONL 和 CLI 诊断
├── repair.stdout / .stderr  # 第一次同会话修正的日志
├── repair-2.stdout / .stderr  # 第二次修正的独立日志
├── repair-3.stdout / .stderr  # 第三次修正的独立日志
├── validation-error.json    # 最近一次校验错误
├── validation-error-N.json  # 各失败轮的校验错误，N=0..3（0 为首轮）
├── score.initial.json       # 首轮不合格的候选文件（如存在）
├── score.repair-N.json      # 第 N 次修正后仍不合格的候选
├── trae-sessions/           # 评分会话记录，不含登录凭据
├── work/                    # Agent 写入的待校验结果
├── score.json               # 校验通过后发布的正式结果
└── success.json             # 正式结果发布后原子写入，含摘要、会话 ID 和修正标记
```

评分会话会落盘，不使用 `--ephemeral`。收集输入通过检查、首轮 Agent 正常结束但候选评分读取或校验失败时，最多自动修正 **3 次**，加上首轮最多 4 轮；任一轮通过全部校验就立即发布正式结果。在同一工作目录和 CLI home 用 `exec resume <thread_id> -` 发送原评分背景、证据和候选路径以及本轮最新校验错误，注明当前修正次数。所有轮都核对 stdout 的 `thread.started.thread_id` 和落盘的 `session_meta.payload.id`，并确认输入及目录代次仍匹配。每轮独立保存日志、错误和仍不合格的评分候选，成功标志的 `repair_attempts` 记录实际修正次数。修正仅针对候选评分，不能改收集事实。

失败不生成新的成功标志。若已开始评分，保留 `error.json` 和诊断日志；若收集输入无效，在启动评分 Agent 前报错，不清理原有结果。首轮或修正轮的进程、会话异常不会继续修正；第 3 次修正仍不合格时停止并记失败。无输出超时仍按模型轮换规则从头重评。末行 JSON 汇总 `scored`、`skipped`、`uncollected`、`failed`、`unfinished`。已结束但未收集或评分失败时退出码为 1，锁占用时为 75。未结束的 repeat 只列出。脚本只产出逐 repeat 评分，不计算跨 repeat 或跨 case 汇总。

本地替身测试（不调用模型）：

```sh
python3 -B -m unittest discover -s run_scripts/evaluator -v
```
