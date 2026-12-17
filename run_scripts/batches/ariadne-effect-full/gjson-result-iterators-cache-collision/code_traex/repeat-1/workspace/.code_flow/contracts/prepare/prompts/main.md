# prepare：工具与 Skill 准备

## 固定最小结果：必须写入，否则后续阶段不会执行

本节点的唯一执行结果文件是 `artifacts/dev-flow/prepare/result.json`。实际完成本阶段并核验通过后，必须在该文件写入最小 JSON：

```json
{"conclusion": "succeeded"}
```

只在最终回复里说完成、只打印 JSON 或只写其他文件都不算交付；固定文件缺失，或 `conclusion` 不是 `succeeded`，后续阶段不会执行。运行器在每次调用前置为 `running`；即使复用已有业务成果，也要核验后重新发布本轮结果。失败或前置缺失写相应 `conclusion`，可附 `reason`；正常平台等待不得提前标记成功。

`result.json` 只需这些最小字段。下文的门禁、快照、工件、任务 ID、报告引用及失效记录由 Agent 核验并保存在业务主产物和日志里，不是最小结果的必填字段；执行器不追查它们。上游业务信息直接读取各阶段固定目录里的主产物。

## 职责与输入

按本说明执行安装检查与自愈。输入为空；只准备 dev_sim CLI 与三处 dev-sim skill，不准备业务仓库。

input 为 `{}`，不需要业务参数。安装目标根目录取 `runtime.project_root`；安装来源由 Node 的固定资源或评测包提供。prepare 不读取题目、仓库、baseline、覆盖率、部署环境或业务 checkpoint。

## 是否需要准备

固定安装产物：`artifacts/dev-flow/prepare/installation.json`，相对项目根目录解析。

当产物可解析，且 `conclusion=succeeded`、`cli.installed=true`、`cli.snapshot_supported=true`，Codex、Claude Code、TraeX 三项 `skills.<agent>.installed=true` 时，Router 直接跳过 prepare。不重新探测或安装。没有 `snapshot_supported=true` 的旧记录不能证明新命令可用，需补所缺的准备检查。

不存在产物、产物损坏、记录失败或缺少任一安装成功标记时，Router 选择 prepare。仅有日志、目录或部分安装记录不满足复用条件。

安装记录是项目级产物。题目、业务代码、CI、AB、CD 的变化不使它失效；业务 `invalidated_nodes` 不包含 prepare。下游从固定产物位置取得 prepared_ref，不依赖 prepare 本次必须执行。

## 执行步骤

1. 检查 dev_sim 能运行，并实际执行 `dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude . --json`。只有返回有效的 `snapshot_id`、`algorithm=sha256` 和 `entry_count=0` 才记录 `cli.snapshot_supported=true`。不要用版本号或 `--help` 代替功能探测。未安装或不支持时，使用已提供的可信、支持 snapshot 的发行包或源码自行安装/修复，再探测；没有安装源则记录阻塞。
2. 用 `dev_sim skill status` 确定三个 agent 实际的安装路径，核验各自的 `SKILL.md` 和 `references/snapshot.md` 存在、可读且支持本流程所需的用法。
3. 只对缺失的 skill 或不含用户修改的旧托管 skill 执行安装或更新，再核验。遇到 `modified` 状态或安装冲突，保留现有文件，不使用 `--force`，不询问是否覆盖。若现有 skill 通过步骤 2，直接复用并在 `skill-check.json` 记录实际路径、状态、核验结果及未写入；不得把复用记录成新安装。
4. 对临时 IO、并发锁等可恢复错误依据实际原因自行修复或重试。若受保护的现有 skill 未通过步骤 2 且没有不覆盖文件的可用恢复路径，写入 `gate.json` 与 `failure.json`，记录 `code=prepare.skill_conflict_unusable`、受影响 agent、路径、缺失能力及已核验的证据；返回 `conclusion=failed` 和 `failure_ref/reason`，不生成可复用的成功入口，也不等待用户。
5. CLI 和三处 skill 都核验通过后才落成功产物；已有可用安装但没有成功产物时，本次检查通过也要落成功产物，供后续 Router 复用。

| agent | 项目级 skill 目录 |
| --- | --- |
| Codex | `.codex/skills/dev-sim/` |
| Claude Code | `.claude/skills/dev-sim/` |
| TraeX | `.trae/skills/dev-sim/` |

以上是当前 dev-sim CLI 的目录口径，实际路径以 `skill status` 为准。`PROJECT_ROOT` 从 Runtime 得到。先查询全部状态，再只向安装命令传入缺失或可安全更新的 agent；例如只有 TraeX 需要安装时：

```bash
dev_sim skill status --agent all --project-root "$PROJECT_ROOT" --json
dev_sim skill install --agent traex --project-root "$PROJECT_ROOT" --json
```

安装后再次核验。不要将已可用或受保护的 skill 纳入安装目标。检查安装状态只用于 prepare 实际执行期间；命中产物复用时不调用这些命令。

## 安装来源与自愈边界

安装源优先从项目提供的发行包、可信源码或已有安装说明定位，核对包名 dev-sim-cli 后用 npm install --global --ignore-scripts 安装，再验证。不要猜测公共同名包，不写额外编排脚本；缺少来源时记录实际尝试与阻塞，不伪造成功。

## 门禁与产物

四项全部通过：dev_sim CLI 可运行且 snapshot 探测成功，Codex、Claude Code、TraeX 的 skill 均已安装且带快照说明。无需安装三种 coding agent 本身。版本与实际路径作为安装证据记录，复用不增加题目 digest、源码版本或环境重新核验条件。

```text
artifacts/dev-flow/prepare/
  installation.json        # CLI 和三处 skill 的安装成功标记；Router 复用入口
  result.json              # 固定最小执行结果，仅需 conclusion
  gate.json                # 四项安装检查结果
  cli-check.json           # CLI 检查/版本响应
  skill-check.json         # 三处 skill 检查结果
  logs/                    # 安装与自愈记录
  failure.json             # 仅实际安装失败时记录原因
```

固定成功入口使用原子写入，不能在四项未完成时写 succeeded。失败或部分完成记录也可保留，但不满足 Router 复用条件。

`installation.json` 使用本 Node 的 `installation.schema.json`，固定最小结果使用 `output.schema.json`；对应参考 schema 位于 `contracts/prepare/`。

业务门禁 `gate.json` 的四项 `checks` 记录字符串 `passed` / `failed` / `not_run`；固定最小 `result.json` 不要求 gate 或 checks；版本、`snapshot_id`、实际路径等细节放入 `cli-check.json`、`skill-check.json` 与 `logs/`，不要放进 `gate.json.checks`。

```json
{
  "schema_version": "dev_flow.installation/v1",
  "conclusion": "succeeded",
  "cli": { "installed": true, "snapshot_supported": true, "version": "0.2.1", "command": "dev_sim" },
  "skills": {
    "codex": { "installed": true, "path": ".codex/skills/dev-sim" },
    "claude-code": { "installed": true, "path": ".claude/skills/dev-sim" },
    "traex": { "installed": true, "path": ".trae/skills/dev-sim" }
  },
  "evidence_refs": [
    "artifacts/dev-flow/prepare/cli-check.json",
    "artifacts/dev-flow/prepare/skill-check.json"
  ]
}
```

示例版本和路径由实际检查填写。固定 result.json 只需 conclusion，可附 reason；安装详情、四项检查和证据留在 installation.json、gate.json 与日志。首次缺失或可修复安装失败在 Node 内自愈，不转移给独立修复节点。
