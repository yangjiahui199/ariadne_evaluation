# 本地快照与跨节点复用

本约定供 Router、implement、ci_test、ab_validate、cd_release 共用。读取项目已安装 `dev-sim` skill 的 `references/snapshot.md`，用 `dev_sim snapshot` 只读计算。不依赖 Git、commit 或推送，不另写哈希算法。安装记录须证明 CLI 支持 snapshot；调用失败或结果不可核验时，不得用历史摘要、文件时间或分支名当作当前证据。

## 统一范围

`implement` 首次改业务文件前，依据当前有效计划和实际项目确定业务根目录，保存 `artifacts/dev-flow/worktree/scope.json`。记录 `worktree_root`（相对 Ariadne project_root）、`source`、`test`、`review`，每组都有 `paths`、`exclude` 两个数组；路径相对业务根目录。后续各方读同一份范围，不各自猜测目录。新增会影响执行的输入未被覆盖时，显式更新范围并记录原因，使相关旧证据失效；不可缩小范围来复用旧成功。

- `source`：业务源码、实际构建输入、依赖锁和构建配置。仅不参与构建或打包的测试文件可排除；构建确实依赖的测试相关文件仍须纳入。
- `test`：UT 及其测试代码、fixtures、测试和覆盖率配置。真实功能测试额外依赖本地脚本或 fixtures 时，也要记录并核验其实际输入。
- `review`：能发现累计违规改动，包含源码、测试、受保护路径，以及可能新增或删除的业务文件；通常选业务根 `.`，不能只扫描允许修改的目录。只排除已确认的运行状态、产物和生成物；不按 `.` 前缀一律排除。

改动前对 review 范围用 `--manifest` 保存 `artifacts/dev-flow/worktree/baseline.json`，含范围、ID、生成时间和逐文件清单。已有基线不得因需求调整、修复或续跑覆盖。改动已存在而无基线时找题目原始清单或等价受控基线；没有依据时不把当前工作区冒充原始状态，也不认定范围门禁已通过。

## 生成、记录与交接

对每组使用 `dev_sim snapshot --project-root <业务根目录> <paths...> --exclude <path> ... --json`，无排除项时省略 `--exclude`。review 比对用 `--manifest`。保存实际返回的 `snapshot_id`，成功返回后记录 UTC ISO 8601 时间（例如 `date -u +%Y-%m-%dT%H:%M:%SZ`），以及实际根目录、范围和原始 JSON；不把命令输出文件写进扫描范围。三组 ID 分别记为 `source_snapshot`、`test_snapshot`、`review_snapshot`；时间分别记为 `snapshot_generated_at`（源码）、`test_snapshot_generated_at`、`review_snapshot_generated_at`。时间用于审计，不参加内容相等判断。空快照不等于 UT 已通过；必需的输入消失时核查并使旧记录失效。

- `implement` 在接手时核对当前源码与实现 TODO；修改结束后重新计算源码，保存 `implementations/source.json` 和成功结果。只证明已实现，不代替 CI 成功。
- `ci_test` 开始、文件修改后和接纳长时结果前刷新相关快照；按子阶段分别找成功记录。`ci-tests/ci.json` 和成功结果记录最终源码/测试 ID 和时间；每个 `attempts/<序号>/meta.json` 保留该次真正使用的 ID、时间、参数和上游工件引用。复用既有记录时，不伪造为本次执行，也不改写当时的快照时间。
- `ab_validate` / `cd_release` 不定义自己的文件集合。先按共享范围核对当前 CI 的源码、测试及 review 证据仍有效，再把 CI 对应的 `source_snapshot`、`snapshot_generated_at` 和实际候选工件绑定到实验/发布记录。候选确实已失效时只记录失效事实并返回 ci_required，不在 AB/CD Node 内编译、部署、测试或自行补 CI。调用返回后的前置补跑遵守本 space Router 的终止提议与 Completion 反馈边界；用户未要求的阶段不执行。
- Router 仅对可能复用的阶段只读计算相关当前 ID、比对产物。可在路由理由中引用核对的 ID 和记录路径，不写基线、不更新 Node 业务结果，也不替 Node 宣布新成功。缺范围、CLI 不可用或不能确认时不复用；初始用户请求可调度核验 Node，已返回调用的缺口按本 space Router 的终止提议与 Completion 反馈边界处理，不自动补跑。

## 成功记录匹配规则

在当前题目/工作区的产物中查找**同一 Node 或子阶段**、同一相关快照、相容的当前约束和参数、匹配的上游工件/部署，以及确实通过门禁且原始报告可核验的完成记录。不能只按文件时间、目录编号、`succeeded` 或“ID 相同”判断。执行中的 Node 续查同一 task ID；该调用已返回时，Router 按终止提议与当前 Completion 反馈边界处理，不凭平台仍在运行自动再次调度。当前尝试失败不能被较早成功掩盖；显式重跑时也不能直接跳过。旧版本结果晚返回，只留历史。缺新字段的历史记录保留作参考，不能直接当作已匹配的通过证据。

- 实现：有效实现 TODO 与实际代码证据；源码变化时先查差异，未必需要重写代码。
- review：固定基线、当前 `review_snapshot`、目录与规则约束。
- UT：当前 `source_snapshot` 和 `test_snapshot`、测试命令及覆盖率口径、实际报告；阈值变化可用同口径原始报告重新核验是否达标。
- compile：`source_snapshot` 和构建参数/命令；compile 的 `--ref` 使用该 ID。deploy/functional 按匹配的工件、部署、环境、套件和实际本地验证输入判断。
- AB/CD：各自参数、当前有效 CI 候选工件，以及 CD 所需的同工件 AB 证据（仅用户要求 AB 时）。

只改不参与构建的 UT 时，review/UT 必须核对新内容；构建输入没变且旧工件有效，可以保留 compile，依赖不变的部署/功能结果也可保留。即使 AB/CD 复用同一工件，也必须先确认当前 CI 门禁重新通过。源码或构建输入变了，标记受影响的旧证据失效，不将旧工件上的成功当作新代码证据。本段定义证据有效性和重验范围，不要求 Router 自动回退或让 Node 跨阶段执行：已获调度的 ci_test 仅在本次 CI 调用内从最早受影响子阶段重验；implement 记录下游失效，AB/CD 的 CI 缺口返回 ci_required。调用返回后的重验调度统一遵守 Router 边界。
