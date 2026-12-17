# SWE-bench Verified 本地评测

本目录独立保存 SWE-bench Verified 数据、case 本地环境适配、两种执行方式、调度、收集、评分和运行产物。
执行使用真实仓库源码和独立 Python 环境，不需要 Docker、容器镜像或 Docker 服务。

两种模式的正式运行结果见 [summary.json](run_scripts/batches/swe-bench-verified-repeat3/summary.json)，
评分汇总见 [evaluation-summary.json](run_scripts/batches/swe-bench-verified-repeat3/evaluation-summary.json)。
逐次运行的候选补丁、验收日志和评分保存在同一批次的对应运行目录中。

支持 `ariadne_traex` 和 `native_traex`。前者直接运行 `ariadne start` / `ariadne submit`，由 Ariadne 自身选择内置默认 Router；
后者直接运行 `traex exec`。两者使用相同任务、源码基线和依赖锁定结果，不安装实验专用 Router、Node 或 skill。
私有 Home 禁用插件、Hooks、skill 依赖自动安装和 bundled skills；每次运行记录 `execution_profile: native_original_task_instruction/v3`。
两种方式在提交任务前统一追加完整原文阅读、需求保真与独立离线实现前缀，正文保持原样。
前缀限定模型只能使用任务原文和当前仓库文件，禁止网上搜索或获取相关 MR/PR、修复提交、历史或后续版本实现等参考资料，
并要求目标契约、Router、Node 和委派任务完整保留这些限制。前缀声明任务约束；工具与网络访问的强制限制需由执行器另行配置。
前缀定义在 `run_scripts/runner/task_prompt.py`，文案版本为 `full_original_user_task/v2`，
实际发送文本保存在 `evidences/messages.json`，版本、完整前缀和摘要保存在批次及运行记录的 `task_instruction` 中。
任务前缀变更后须使用新批次 ID，保留旧批次的运行条件和证据。
模型、provider 和 reasoning 参数在批次启动时固定，保存在 `meta.json` 和每次运行的 `result.json` 中。

## 目录

```text
swe-bench-verified-cases/
├── cases/                       # 活动样本的上游原始数据，每条一个 JSON
├── benchmark_cases/<case>/       # 本地环境、任务、评分规则和收集 Schema
├── source_baselines/            # 35 个案例的固定源码基线及恢复入口
├── run_scripts/
│   ├── setup/                   # 本地工具初始化、生成和逐条验证
│   ├── runner/                  # 两方式执行、调度、进程监督、文件隔离
│   ├── collector/               # 独立验收和事实收集
│   ├── evaluator/               # 官方规则评分、证据校验和汇总
│   ├── depends/                 # 固定版本的官方评分源码及安装／测试配置参考
│   ├── expers/                  # 当前仅保留 repeat3 实验配置
│   └── batches/                 # 所有本地运行输出
├── local_runtime/               # 运行时生成的本地环境与缓存，不随发布保留
├── instance_ids.txt             # 活动的 35 个 ID，顺序与 repeat3 一致
├── swe-bench-verified-35.jsonl   # 同一批活动样本的原始数据
└── manifest.json                # 数据版本、当前案例清单及校验码
```

本目录保留案例定义、固定源码基线、正式运行的 workspace、候选补丁、验收日志和评分。
workspace 保留任务源码与实际修改；可重建的 Python／pytest 缓存、构建目录及未纳入源码指纹的编译产物已清理。重新运行测试前需安装依赖并重新编译扩展。
固定源码基线的校验与恢复方法见 [source_baselines/README.md](source_baselines/README.md)。
`local_runtime/` 为初始化时生成的本地环境与缓存，本次发布不保留；重新执行评测前需按下文初始化。
独立运行 Home 的 `auth.json` 包含登录凭据，不归档到公开证据；仓库根目录的 `.gitignore` 排除所有 `.runtime/` 目录。
已删除的 Git 元数据归档和 Git LFS 恢复分卷不属于本次发布内容。
现有项目的 `benchmark_cases/`、`run_scripts/`、实验定义及 batch 不参与本框架执行。
本框架不从旧运行器导入模块；进程监督代码在新目录中独立维护。

## 初始化与验证

从本目录运行以下命令。运行器使用 Linux、系统 Python 3.11、Git、bubblewrap，以及已安装的 `ariadne` 和 `traex`。
涉及 C 扩展的 case 使用本机已有的 C/C++ 编译器。

```sh
python3 -B run_scripts/setup/bootstrap.py --pool
python3 -B run_scripts/setup/generate.py
python3 -B run_scripts/setup/validate.py --all
```

初始化只在本目录内安装 uv、Python 3.9 和需要的读取工具，不改系统包。
Python 3.11 使用系统已有解释器；case 的包安装到各自独立的 venv。
优先从 Git 取得原始提交，工作区使用独立 Git 对象库。Git 传输不可用时，可下载该提交的官方源码归档，建立本地 Git 基线；
归档 URL/摘要、原始提交和实际本地基线分别保存于 `source.json`，不把本地基线冒充原始提交。
下载使用公开 HTTPS 地址或镜像，命令和退出结果均归档；Git 缓存锁跨进程持有，并在确认无活跃 Git 后恢复中断遗留的锁。

验证器逐条执行：基线 + 官方测试补丁，随后参考修复 + 官方测试补丁。
基线必须按固定官方 parser 和 F2P 列表判为全部非通过；基线 P2P 结果保留为诊断。
Django 子测试失败时可能将后续测试名称拼接到同一行，部分上游 F2P ID 因此没有独立解析结果；原始日志与这些未解析 ID 在验证报告中单列。
参考修复必须按官方规则达到 `resolved=true`，包括完整满足所有声明的 P2P 条件。
结果保存在 `local_runtime/validation/<case>/result.json`。源码、环境声明、官方评分版本及验收日志的校验码参与缓存有效性检查。

仅验证某两条或强制重验：

```sh
python3 -B run_scripts/setup/validate.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json
python3 -B run_scripts/setup/validate.py --case pytest-dev__pytest-7571 --case sphinx-doc__sphinx-9229
python3 -B run_scripts/setup/validate.py --case <case_id> --force
```

## 运行两种方式

实验文件采用与效果／消融实验一致的基础字段，常规启动只需要指定配置路径。
当前仅保留正式配置 `swe-bench-verified-repeat3`，包含 35 case × 2 mode × 3 repeat，共 210 次运行。

```sh
# 正式实验
python3 -B run_scripts/runner/run.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json

```

实验文件使用以下 7 个基础字段：

| 字段 | 作用 |
| --- | --- |
| `experiment_id` | 实验标识，同时作为默认批次目录名 |
| `description` | 实验说明 |
| `case_ids` | 选中的 case |
| `repeat` | 每个 case、每种模式的重复次数 |
| `git_baseline` | 固定源码基线；SWE-bench 要求为 `true` |
| `modes` | 执行方式，与其他实验一样使用 `id` |
| `trae_homes` | Home 池，每项使用 `id`、`home`、`concurrency` |

正式实验 `experiment_id` 为 `swe-bench-verified-repeat3`。执行方式变化时使用新批次，不在已有批次混入新结果。
新实验仅跑一种方式时，将 `modes` 改为 `["ariadne_traex"]` 或 `["native_traex"]`；已有批次临时选择一种方式使用 `--mode`。
运行器默认补齐缺失／过期的本地验收（有效缓存会跳过），整批模型运行结束后默认完成收集、独立测试和评分，默认收集并发为 2。
模型并发只由 `trae_homes` 控制：所有已启用 Home 的 `concurrency` 相加就是最大模型并发，没有额外的全局上限或 CPU 启动门槛。
两个 Home 各 4 个槽位时，本运行器最多同时派发 8 次 `case × mode × repeat` 运行。Home ID 与已启用的登录目录须分别唯一，并发数须为正整数。Home 配置在启动时读取，占用计数属于本运行器；同时启动不同批次时各自计算名额。
正式配置使用Researcher 03 `researcher-03`（`/opt/reviewer/trae/researcher-03`）和Researcher 02 `researcher-02`（`/root/.trae/cli`），各 4 个槽位，总模型并发为 8；35 case × 2 mode × 3 repeat 共计划 210 次运行。
`home` 指向已有登录目录，运行使用各自私有的会话目录；旧 `auth_home` 字段仍兼容读取。

配置在每次启动时读取一次。相同 `experiment_id` 默认接续已有批次，证据完整的已完成项会跳过。首次声明的 case、mode、repeat 和 Git 基线固定；改变实验计划须使用新的标识。`--case`、`--mode` 只筛选本次执行范围，保留整批统计计划和分母。

批次 ID、模型及运行开关的命令行覆盖继续兼容，优先级为命令行显式值高于配置；已固定的模型参数不能在同批次中更改。模型并发统一在 Home 池中设置。临时预览可使用：

```sh
python3 -B run_scripts/runner/run.py run_scripts/expers/swe-bench-verified-repeat3 --dry-run
```

模型、provider 和 reasoning 首次启动时读取共享 TraeX 配置，再写入本次私有 home；批次恢复时沿用首次固定的值。
旧配置中的 `batch_id`、模型字段、`validate`、`postprocess`、`dry_run`、`force` 和 `collection_concurrency` 仍可作为可选覆盖读取，常规配置无需重复声明。
账号池中的 `home` 是已有登录凭据的只读来源；每个 repeat 将凭据复制到自己的运行 home，原 home 不会被运行器改写。
每次运行的共享配置、CLI 会话、记忆和 Ariadne 状态使用独立位置。模型不会继承旧实验的记忆、技能或 fallback 配置。
`features.plugins=false` 关闭插件加载与默认市场插件安装，`skills.bundled.enabled=false` 关闭系统 bundled skills。
凭据文件不归档到 `evidences/`。

每次运行的布局：

```text
<batch>/<case>/<mode>/repeat-N/
├── case_snapshot/               # 冻结的 case、环境、规则和依赖锁
├── workspace/                   # 模型实际修改的源码
├── .runtime/                    # 该次运行的 venv 与 CLI/Ariadne home
├── evidences/                   # 原始命令、终态、会话及 candidate.patch
├── collection/                  # 独立验收工作区、测试日志、collected.json
├── evaluation/                  # score.json 与成功标记
├── result.json
└── finished.json
```

模型在 Linux mount/PID namespace 中运行。宿主文件系统只读，项目其他目录被隐藏；只有当前 workspace、runtime 和它们的私有 `/tmp` 可持久写入。
参考修复、官方测试补丁、其他 repeat 和历史评分不会暴露给执行模型。
收集器在新的源码和 venv 中应用冻结候选与官方测试补丁，模型环境和自写测试输出不作为验收结果。
进程监督只回收当前命令的本地后代，保留主命令退出码，不按进程关键词清理宿主其他任务。

## 收集、评分和状态

三个入口独立维护，共用本框架自己的单项互斥锁。可以与运行器处理不同 repeat：

```sh
python3 -B run_scripts/collector/collect.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json
python3 -B run_scripts/evaluator/evaluate.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json
python3 -B run_scripts/status.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json
```

这些入口统一接受实验配置文件／目录、批次 ID 或批次目录。通过配置路径定位默认批次后，收集和评分使用该批次已归档的元数据与候选快照，保持运行时 case、模式、repeat 和评分规则的对应关系。
批次尚未运行时，后处理返回明确的缺失批次错误，完成运行后再执行；默认完整运行入口已自动处理收集和评分。
收集和评分支持 `--watch`。批次在验证、模型执行、收集和评分期间保持 `running`，通过 `phase` 区分阶段，结束后才写入终态；同批次运行器锁覆盖整个流程。
收集器与自动收集共用互斥锁，遇到已有收集会等待。评分监听还会等待正在运行的收集器／收集监听；观察到上游结束后再做一次最终扫描，避免漏掉最后完成的项目。运行器异常消失时，监听会识别已释放的运行器锁；剩余项目缺证据时返回非零退出码。
`--case`、`--mode`、`--repeat` 可限制单项后处理；`--force` 强制重收或重评，不重跑模型。
完整运行入口使用 `--postprocess` 时，会记录收集／评分的失败数量，并在后处理失败时返回非零退出码。上游已停止但仍有未收集／未评分的计划项时，独立后处理入口也返回非零退出码；官方验收的正常 0 分仍是有效评分结果。

```sh
python3 -B run_scripts/collector/collect.py smoke-01 --case <id> --mode native_traex --repeat 1 --force
python3 -B run_scripts/evaluator/evaluate.py smoke-01 --case <id> --mode native_traex --repeat 1 --force
```

评分使用 SWE-bench 专项规则：固定官方 parser 和 `FAIL_TO_PASS` / `PASS_TO_PASS` 条件判定 `resolved`。
`resolved=true` 为 100 分，否则为 0 分，测试比例、环境故障、执行状态、成本和覆盖率单列。
官方纯 Python 评分/日志解析源码固定到 `02e7a74ffd0b707aab73d203fe87bdc7c76afc8e`；经典安装/测试命令参考固定到 `726c5461e2ef52d83cf1ea2107870a8bb3328d57`。
`run_scripts/depends/upstream/source.json` 保存实际官方源码的 SHA-256，评分前校验，源码未改写。
本地解释器、依赖和执行方式的变化记录在各 case 的 `environment.json` 中，结果明确标记为本地适配环境。

Django unittest 会把测试 ID 与描述/结果分行输出。适配器保留原始日志，为同一次已观察到的结果补充稳定 ID 别名，记录原始行号；官方 parser 和评分条件不变。
Matplotlib、Seaborn 和 Xarray 的逐项 verbose 结果也保存原始行号及对应状态别名；维护性测试的 SKIP 交给固定官方规则判断。
评分器重新核对原始/派生日志、候选、收集文件和规则的摘要，证据变化时报错，不发布有效分数。
测试诊断区分实际失败与缺失结果，缺失的必需测试记录为 `unknown`。汇总还会复核原始证据和运行身份，只纳入有效分数。
模型结束或 Ariadne Completion 通过不代表 `resolved`；该指标由后续独立验收决定。

`summary.json` 先按各 case 的 repeat 求均值，再对 case 等权汇总。
尚未全部评分时，解决率留空，并报告覆盖率与已解决数量下界；环境错误和未评分样本不从声明的样本数中删除。

## 运行恢复

同 Batch ID 重启时，只有完成标记、运行身份、终态命令、case 快照和冻结候选全部匹配才跳过。丢失或损坏完成证据的项目会重新执行，缺失项目仍保留在声明的计划和覆盖率分母中。
未完成的模型调用会重建本次 repeat，从新的独立工作区重新执行；该方式会替换上次未完成运行的目录及证据。
若模型已有经过核验的终态，只在候选冻结阶段中断，可恢复该阶段并保留原始错误及实际恢复时间，不重复调用模型。
使用 `--force` 会重建选中的完整 repeat。
运行器仍在执行时，删除或替换整个 `<batch>/<case>/<mode>/repeat-N/` 会只重新入队该项，范围包括模型执行和后处理阶段。运行中的旧工作线程先停止并回收其命令后代，释放 Home 名额后才重跑；旧线程的错误收尾不会把已删除目录重新建回。完成项通常在下一次调度扫描（约 0.5 秒）发现删除；后处理期间在当前后处理结束后回到模型队列。脚本退出后重新启动同一条命令可处理已删除的项目。
删除单个日志或标记文件不会在运行中自动重跑模型；重启时会校验完成证据。删除 `collection/` 或 `evaluation/` 只影响各自的后处理阶段，继续执行对应入口或重新启动完整运行器可补齐。
收到 SIGINT／SIGTERM 后，排队项不再启动，命令及缓存锁等待响应取消；运行器等待当前命令后代回收后退出。重新执行同一条启动命令可续跑。普通失败项会释放 Home 名额继续其他项目，在本次批次内不会无限重试。

## 数据来源与检查

上游数据为 [princeton-nlp/SWE-bench_Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified) 的 `default/test`，版本 `c104f840cc67f8b6eec6f759ebc8b2693d585d4a`。
SWE-bench Verified 包含 500 个经人工验证的真实 GitHub issue／PR 样本，任务文本主要为英语，使用测试验证问题修复。
原始数据集对应论文为 *SWE-bench: Can Language Models Resolve Real-World GitHub Issues?*；上游地址、版本和数据校验码保存在 `manifest.json`。
当前评测使用 `manifest.json` 和 `instance_ids.txt` 所列的 35 个案例，清单及顺序与 `swe-bench-verified-repeat3` 配置一致。两种执行方式分别运行三次，共 210 次正式运行；任务配置、候选补丁、验收日志和评分保存在对应批次中。
原始数据保留全部 13 个字段；`FAIL_TO_PASS` 和 `PASS_TO_PASS` 保持上游 JSON 字符串格式。

| 字段 | 含义 |
| --- | --- |
| `instance_id` | 案例的唯一标识 |
| `repo` | GitHub 仓库的 owner/name |
| `base_commit` | 应用修复前的源码提交 |
| `problem_statement` | issue 标题和正文 |
| `hints_text` | 上游提供的问题讨论提示 |
| `created_at` | 对应 PR 的创建时间 |
| `version` | 安装与评测使用的项目版本 |
| `environment_setup_commit` | 环境安装所用的提交 |
| `patch` | 官方参考修复补丁 |
| `test_patch` | 官方测试补丁 |
| `FAIL_TO_PASS` | 修复前失败、修复后应通过的测试列表，保存为 JSON 字符串 |
| `PASS_TO_PASS` | 修复前后均应通过的回归测试列表，保存为 JSON 字符串 |
| `difficulty` | 上游标注的难度 |

参考修复及官方评分测试仅用于评测侧的环境验收和结果判定，不作为执行模型的输入。

```sh
python3 -B -m unittest discover -s run_scripts/tests -v
```

回归检查覆盖独立文件系统、单项锁、缺失测试、回归失败、候选摘要篡改、忽略目录的补丁冻结和中断 Git 缓存恢复。

正式实验全部完成及评分后，可按需重新生成核验报告。完整审计依赖 `local_runtime/` 中的原始数据、环境验收及回归检查材料，需先按初始化与验证步骤重新准备这些材料：

```sh
# 核对实际的 210 次运行
python3 -B run_scripts/setup/audit.py run_scripts/expers/swe-bench-verified-repeat3/experiment.json
```

该入口按批次实际 case × mode × repeat 计划核对所有候选、评分及证据，并按 manifest 声明的数量复核活动数据及定义（当前 35 条）、原始 parquet、官方基线／参考日志、回归检查证据和既有项目改动范围。
输出的 `verification.json` 是可重新生成的辅助核验报告，本次发布不保留；正式得分与原始证据仍以对应运行目录及批次汇总为准。
审计支持单一模式、任意正整数 repeat 和真实 0 分结果；未完成或缺少验收证据时会指出具体运行目录。旧 `--batch <id>` 调用保持兼容。
