# dev_sim

用于长时研发任务评测的本地 CLI 模拟器。提供独立的编译、部署、功能测试、AB 验证和 CD 发布任务，使用方负责决定调用顺序、传递产物、处理失败和循环。

**五类任务都是模拟。** 模拟任务不读取或编译业务仓库，不执行测试代码，不访问网络，不部署真实环境，不实际发布。输入中的 repo、ref、artifact、env 等是普通字符串，CLI 不将其当作 shell 命令执行。另有独立的 `snapshot` 命令，只读计算指定本地文件的摘要。

## 安装和开始使用

需要 Node.js 22 或以上，无第三方运行时依赖，不需要构建。

CLI 使用 JavaScript ES Modules 编写。安装命令名为 `dev_sim`，npm 包名为 `dev-sim-cli`。可从内部 Git 的固定版本安装，需要该仓库的 SSH 读取权限：

```bash
npm install -g --ignore-scripts 'git+ssh://git@internal-source-002.invalid:redacted-repository'
dev_sim --version --json
```

npm registry 发行目标配置为 ByteDance 内部 registry。Git tag 发布和 registry 上传是独立状态；先查询确认 registry 中已有目标版本，再使用 registry 安装：

```bash
npm view dev-sim-cli@0.2.9 version --registry=https://internal-source-003.invalid
npm install -g --ignore-scripts dev-sim-cli@0.2.9 --registry=https://internal-source-003.invalid
```

```bash
# 在本仓库安装 CLI 链接。
npm link --ignore-scripts
dev_sim --help

# 或者直接运行，无需安装。
node /path/to/dev_sim/bin/dev_sim.js --help
```

在需要运行模拟任务的项目目录中：

```bash

dev_sim compile create \
  --repo example/service \
  --ref abc123 \
  --target server \
  --request-id build-attempt-1 \
  --json
```

创建立即返回一个 `id`，如 `compile_` 加 32 位十六进制字符串，以及初始状态、模拟时长和预计结束时间。随后使用这个 ID 查询：

```bash
dev_sim compile status <id> --json
dev_sim compile progress <id> --json
dev_sim compile get <id> --json
dev_sim compile logs <id> --after 0 --limit 20 --json
dev_sim compile cancel <id> --reason '已被新提交替代' --json
dev_sim compile list --status canceled --limit 20 --json
```

`<id>` 是占位符，需要替换成创建响应中的真实 ID。也可以使用 `--id <id>`。默认输出适合终端阅读，自动化调用建议始终使用 `--json`。

## 五种独立能力

| 子命令 | 必填参数 | 可选参数 | 默认模拟总时长 |
| --- | --- | --- | --- |
| `compile` | `--repo`、`--ref` | `--target`，默认 `default` | 30–50 分钟 |
| `deploy` | `--service`、`--artifact`、`--env` | 无 | 20–40 分钟 |
| `test` | `--suite`、`--env` | `--service` | 30–50 分钟 |
| `ab` | `--baseline`、`--candidate`、`--metric`、`--env` | `--traffic-percent`，默认 10，范围 `(0, 100]` | 2–4 小时 |
| `cd` | `--service`、`--artifact`、`--env` | `--strategy`，默认 `canary`，可选 `rolling` / `blue-green` | 10–15 小时 |

所有创建命令支持可选的 `--request-id <key>`。每次重试同一逻辑提交应使用同一个 key；要启动新一轮任务，需要使用新 key 或省略该参数。

```bash
dev_sim deploy create --service example.api --artifact artifact-v2 --env staging --json
dev_sim test create --suite regression --env staging --service example.api --json
dev_sim ab create --baseline artifact-v1 --candidate artifact-v2 \
  --metric p99_latency --env experiment --traffic-percent 10 --json
dev_sim cd create --service example.api --artifact artifact-v2 --env production \
  --strategy canary --json
```

引用字段不强制对应本模拟器生成的其他任务或产物。例如可以直接创建 CD 发布任务，不需要先运行 compile。模拟器校验各命令的必填字段、参数类型和取值，但不对调用方施加工作流。

AB 的 baseline 和 candidate 必须不同。未知参数、重复参数、空字符串、控制字符、超长字符串、无效 ID 或越界数值会返回明确的校验错误，不创建任务。

## 本地文件快照

`dev_sim snapshot <path>...` 根据实际内容计算一个确定性的 `snapshot_id`，不要求有 Git 仓库、提交或模拟任务。可混传文件和目录，也可用 `.` 递归扫描根目录：

```bash
# 源码及构建输入；路径按实际项目调整。
dev_sim snapshot src package.json package-lock.json --json

# 独立计算 UT 快照；返回逐文件清单以便对比变更。
dev_sim snapshot tests test.config.js --manifest --json

# 目录内混有生成物时，显式排除，不使用隐式 glob。
dev_sim snapshot . --project-root /path/to/project \
  --exclude artifacts --exclude coverage --exclude .ariadne --json
```

- `--project-root` 默认为当前目录，不向上查找项目根。输入与 `--exclude` 的相对路径都以该根目录为准；也支持根内绝对路径。`--exclude` 可重复，按路径精确匹配或排除整个子树，不解释通配符。
- 默认跳过 `.git` 和 `.dev_sim_data`；其他隐藏文件正常计入。普通文件逐个流式读内容；符号链接只哈希链接目标文本，不跟随。空目录不计入，时间戳、权限和绝对根路径不参与 ID。建议在没有写入时计算，命令不是原子文件系统快照。
- 同一文件只算一次。按根相对路径排序后，由路径、类型和内容哈希生成一个 SHA-256 总摘要；文件更名、增加、删除或内容变化都会改变 ID。
- 默认只打印 ID；`--json` 返回 `version`、`algorithm`、`snapshot_id` 和 `entry_count`；`--manifest` 附加逐条 `{path, type, sha256}`。命令不写文件或缓存。如重定向保存清单，把输出放在扫描范围外或显式排除。

`dev_sim compile create --ref` 可以使用 `snapshot_id` 作为本地版本标识。`compile` 仍是模拟任务，不会凭该标识读取、校验或编译源码。

## 查询接口

五类能力支持相同的操作：

| 操作 | 返回内容 |
| --- | --- |
| `create` | 创建任务，返回 ID、初始详情及 `reused` |
| `status <id>` | 任务状态、创建时间、开始时间、结束时间 |
| `progress <id>` | 状态、进度百分比、当前阶段、模拟时长、已用/剩余实际秒数、预计结束时间 |
| `metrics <id>` | 一次性只读快照：当前状态、观测时间、阶段、进度指标与已发生的故障指标 |
| `get <id>` / `details <id>` | 输入参数、所有阶段的当前状态、最终产物或错误、取消信息 |
| `logs <id> --after <seq> --limit <n>` | 已发生的详细日志，包含序号、时间、级别、阶段和消息 |
| `list --status <state> --offset <n> --limit <n>` | 当前项目内该能力的任务，按创建时间倒序；相同时间按 ID 排序 |
| `cancel <id> --reason <text>` | 取消尚未结束的任务，返回详情和 `changed` |

`logs` 和 `list` 默认每页 100 条，上限 1000。日志响应中的 `next_after` 可以作为下次 `--after`；`has_more=true` 表示当前已有日志还未取完，`false` 不表示任务已结束。任务执行期间可以继续轮询同一个游标。

`list` 的 `total` 是按状态筛选后的数量，`offset` 也是对筛选后的结果分页。

状态为 `queued → running → succeeded / failed`。未结束任务可进入 `canceled`。结束和取消都是稳定终态；取消重复执行安全，`changed=false` 表示本次没有新增取消记录。取消已成功/失败任务不会更改其结果。

`progress_percent` 表示选定执行时间已经消耗的比例；失败终态也为 100%，不表示业务成功。取消后进度冻结。`elapsed_seconds` 和 `remaining_seconds` 是实际墙钟秒数；`duration_seconds` 是创建时抽取的模拟总时长。

`dev_sim <kind> metrics <id> --json` 在排队、运行和终态都可查询，不创建或修改任务。`normal_metrics` 返回进度、已用与剩余秒数、已通过与全部阶段数，以及当前运行阶段已用秒数（没有运行阶段时为 `null`）。`error_metrics` 返回已观察到的任务错误数、失败阶段数和最近错误（`code`、`message`、`stage`，没有时为 `null`）。这是模拟任务的运行指标，不是实际构建、服务健康或实验性能测量；错误尚未出现时返回零。新建任务在创建时确定成败；若会失败，也会在该阶段内固定一个故障发生时间。到这一刻后，指标与日志才显示故障，查询不会重新抽样。`error_metrics.incident` 提供 `severity`、`occurred_at`、`requires_stop` 和 `retryable`；故障已发生且任务仍在运行时 `requires_stop=true`。查询不自动停止或重试任务。

成功的 `get` 响应包含 `result`：编译给出 `sim://artifacts/...`，部署给出 `sim://deployments/...`，测试/AB 给出报告引用，CD 给出发布引用。它们是模拟标识符，不是实际文件或可访问的网站。失败终态的 `get.error` 包含 `code`、`message`、`stage`，日志提供相应失败上下文。运行中出现严重故障不等于任务已终止；以 `status` 或 `get` 核对终态。旧任务记录没有运行期故障时，仍按原计划在失败终态报告错误。

## 时间与持久化

模拟器没有后台 worker、定时进程或真实 CI 系统。创建时生成一份不可变的任务计划；每次查询根据已保存的时间线和当前系统时间计算状态。关闭终端或重启 CLI 后任务仍继续推进，进度不会因为查询而重新抽样。

创建时先在设定区间抽取**包含排队在内的总时长**。前 5% 用于模拟排队，剩余时间用于各执行阶段。成功任务完成所有阶段；失败任务在该能力指定的失败阶段结束，未执行阶段标记为 skipped。成功和失败任务都会消耗预先选定的总时长。是否结束以查询状态为准。

```text
<project-root>/
  .dev_sim_data/
    tasks/
      compile/
        compile_<id>/
          task.json          # 输入和任务计划
          timeline.json      # 创建时确定的完整模拟日志时间线
          cancellation.json  # 仅在取消时产生，包含取消时间和原因
      deploy/
      test/
      ab/
      cd/
```

CLI 查询只返回截止当前时间已经发生的日志。取消后隐藏后续日志，追加一条取消事件，并冻结进度。`task.json` 不是不断更新的状态快照；查询当前状态应使用 CLI。

任务先写临时目录，然后原子发布。多个进程可以同时读写不同任务；重复 request-id 只有一个创建者，其余复用同一任务。取消通过不可覆盖的原子文件发布，因此并发取消只记录一次。无需长期持有文件锁。进程被强制终止在发布前时，可能留下 `.creating-*` 或 `.tmp` 文件；它们不作为有效任务，确认没有写入进程后可手工删除。

本版是本地 mock，任务计划和结果在磁盘上可读，不提供防篡改隔离。时间基于系统墙钟，应保持时钟稳定。模拟失败不会自动创建重试、回滚或其他任务，这些策略由调用方实现。

使用 `dev_sim doctor --json` 审计已保存的任务数据：校验任务 ID/目录结构、必需文件、任务时间关系、完整日志时间线及取消记录。附加 JSON/JSONL 验证证据也做语法检查；临时文件与锁单独报告，遇到损坏数据退出 1，不改写文件。

## 自动化与错误处理

`--json` 下每次命令成功时 stdout 只输出一个 JSON 对象；命令错误时 stderr 输出一个错误对象，stdout 为空：

```json
{"error":{"code":"VALIDATION_ERROR","message":"..."}}
```

| 退出码 | 含义 |
| --- | --- |
| 0 | CLI 调用成功，包括查询得到业务状态 `failed` / `canceled` |
| 1 | 文件 IO 错误或损坏的数据（`IO_ERROR` / `DATA_ERROR`） |
| 2 | 请求无效或任务无法创建（`VALIDATION_ERROR` / `CONFIG_ERROR`） |
| 3 | 指定任务或必要任务数据不存在（`NOT_FOUND`） |
| 4 | request-id 参数冲突、skill 修改冲突或安装锁冲突（`CONFLICT`） |

自动化调用应先检查 CLI 退出码，再检查任务 `status`。不要将“查询命令成功”解释为“任务已经成功”。轮询间隔由使用方决定；`progress.remaining_seconds` 可辅助决定何时再次查询。

## Coding agent skill

CLI 从 0.2.0 起自带完整的 [dev-sim skill](skills/dev-sim/SKILL.md)。主入口只负责介绍、准备流程和导航，安装检查、通用任务操作、五种能力以及 skill 管理分别位于 `references/`。`scripts/check_cli.mjs` 实际检查 CLI 是否存在、版本是否满足要求；不会自动下载未知 npm 包。

```bash
# 在当前项目安装到三个主要 coding agent 目录。
dev_sim skill install --agent all --json

# 按需选择一个或多个 agent，也可指定其他项目。
dev_sim skill install --agent codex,claude-code --project-root /path/to/project --json
dev_sim skill status --agent all --json
dev_sim skill list --json
```

| agent | 项目级目录 | 别名 |
| --- | --- | --- |
| `codex` | `.codex/skills/dev-sim/` | `codex-legacy`（兼容已有命令） |
| `claude-code` | `.claude/skills/dev-sim/` | `claude` |
| `traex` | `.trae/skills/dev-sim/` | `trae`、`traecli` |

`all` 包括表中的三种 agent。安装完整复制 skill 及子文件，不创建指向源码仓库的软链接，也不需要目标 agent 的 CLI 已安装。安装后在目标 agent 中刷新 skills 或新开会话；agent 自身的禁用配置仍可能影响发现。

重复安装相同内容返回 `unchanged`。完整、未被修改的旧托管版本可以自动更新；对修改过的版本返回冲突，需要保留本地修改或显式 `--force` 替换。安装只管理 `dev-sim` 目录，其他 skills 保持原样。为避免项目安装写到外部目录，目标、父目录或 skill 内容中的软链接会被拒绝。

安装先检查全部目标，再分阶段发布，遇到普通 IO 错误会回滚已替换目录。多个安装进程由 `.dev_sim_data/skill-install.lock` 串行化；冲突后可重试。若进程被强制终止，核实锁里记录的 PID 已退出后再清理遗留锁。任务操作不使用该锁。

## 测试和实现结构

```bash
npm run check
npm test
npm run test:unit
npm run test:functional
npm run test:regression
npm run test:skill
```

单元测试用注入的时钟覆盖正常推进、阶段边界、成功/失败、取消冻结和任务规则。功能测试启动真正的 CLI 子进程，覆盖五种能力的全套接口、错误码、跨进程持久化、并发创建/取消。测试使用独立的临时项目，默认时间区间也有单独断言。

回归测试逐个能力验证磁盘失败率 `0 → 1 → 删除配置恢复默认`，以及旧任务固定、坏配置不阻塞查询/取消、损坏任务记录的拒绝。Skill 测试覆盖目录映射、结构/链接、实际执行文档示例、CLI 安装检查的成功/缺失/旧版本/错误路径、重复安装、修改冲突、更新、强制替换、并发、软链接拒绝和故障回滚。打包测试从 npm tarball 离线安装 CLI，再安装和运行三种 agent 目录中的 skill 检查脚本。

真实等待验收需要单独运行，不包含在快速测试中。各任务按默认时间区间运行，包含失败后的恢复任务，整轮最长约 30 小时：

```bash
node scripts/live-verify.mjs /absolute/project /absolute/path/to/dev_sim
```

该脚本在指定目录创建独立验收项目，不修改已有项目。通过独立 CLI 进程轮询五类成功、失败、取消任务，失败后创建恢复尝试，验证进度和日志增长、去重、取消后进度冻结及最终 doctor 校验。原始 CLI 响应和摘要位于 `.dev_sim_data/validations/<run-id>/`；不注入时钟、不改任务时间戳。它会产生真实的模拟任务数据，运行前应确认目标项目。

## 发布

Git 发行使用固定 tag（如 `v0.2.9`）和对应的 release 分支，安装命令固定 tag，不能依赖会移动的分支 HEAD。首次发布前运行 `npm run release:check`；发布后核对远端 tag 指向的 commit，并从 Git URL 安装验证。

`npm publish` 需要目标 registry 的发布身份；Git tag 存在不等于 registry 已上传。包的 `publishConfig.registry` 固定为内部 registry，避免无意发布到公共 npm。

```bash
npm login --registry=https://internal-source-003.invalid
npm whoami --registry=https://internal-source-003.invalid
npm run release:pack
npm publish .dev_sim_data/releases/0.2.9/dev-sim-cli-0.2.9.tgz --registry=https://internal-source-003.invalid --tag latest
npm view dev-sim-cli@0.2.9 version dist.integrity --registry=https://internal-source-003.invalid
```

`release:pack` 先运行语法、全套自动化测试和包内容检查，再生成 tarball 与 SHA-256/integrity 清单。发布后应从 registry 在空目录安装，核对版本、完整性、CLI 和 skill，最后将发布查询结果归档。已有版本不得重新覆盖；后续改动需提升版本再发布。内部发行默认保留 `UNLICENSED`；公开发行前需明确公开范围和许可证。

- `src/capabilities.js`：能力、参数和阶段定义。
- `src/config.js`：配置 schema、默认值、根目录和配置发现。
- `src/engine.js`：采样、任务计划、按时间投影状态与日志。
- `src/store.js`：任务持久化、原子创建/取消和去重。
- `src/records.js`：任务记录和时间线完整性校验。
- `src/skills.js`：项目级 skill 安装、状态、更新和回滚。
- `src/cli.js`：命令解析、接口和输出。
- `skills/dev-sim/`：随 CLI 打包的分层 skill。
- `test/`：单元和真实 CLI 功能测试。

增加能力时先定义独立的参数、阶段和结果，再增加相应测试；编排逻辑继续由调用方维护。
