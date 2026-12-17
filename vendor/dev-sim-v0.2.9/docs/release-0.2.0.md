# First release: 0.2.0

本版本是首个可分发版本，使用 `release/v0.2.0` 分支和 `v0.2.0` tag。CLI 使用 Node.js 22+ JavaScript ES Modules，无第三方运行时依赖，命令名 `dev_sim`，包名 `dev-sim-cli`。

Git 安装方式：

```bash
npm install -g --ignore-scripts 'git+ssh://git@internal-source-023.invalid:redacted-repository'
dev_sim skill install --agent all --project-root /path/to/project --json
```

npm registry 目标为 `https://internal-source-003.invalid`。本轮候选包的 registry 上传实际返回 `ENEEDAUTH`，需要完成该 registry 的 npm 登录；不能将 Git 发行称为 npm registry 发布。Registry 发布/安装应以 `npm view dev-sim-cli@0.2.0` 和空目录安装结果为证据。

## 验证

- 71 项自动化测试全部通过，包含 UT、真实 CLI 子进程、配置变更、skill 安装/回滚、打包安装和项目目录审计。
- 在本项目根目录开展了一次真实等待验收，实际经过 **300.135 秒**，完成 **20 个任务、588 次 CLI 调用**。
- 每种能力均完成成功、失败、运行中取消、失败后新任务恢复四个场景。
- 每次查询使用新 CLI 进程，记录实际时间、状态、阶段、进度、日志游标；不注入时钟，不修改任务时间戳。
- 默认配置文件保持不变：失败概率全部为 0，time_scale=1。专项配置位于 `.dev_sim/scenarios/<run-id>/`，仅调整验证用倍率，保留原始模拟时长区间。
- `doctor` 对 16 份配置及 20 个任务进行了完整性检查，零错误、零警告。

正常成功场景的实际观察时间：

| 能力 | 模拟时长 | 倍率 | 实际观察到完成 |
| --- | --- | --- | --- |
| compile | 2916 秒 | 12 | 246.865 秒 |
| deploy | 1368 秒 | 8 | 177.004 秒 |
| test | 2781 秒 | 12 | 235.319 秒 |
| ab | 10819 秒 | 60 | 188.340 秒 |
| cd | 49627 秒 | 240 | 211.547 秒 |

各任务并发运行，观察完成时间包含轮询间隔。以上是加速配置下的真实等待，不是按 1 倍倍率连续等待 10–15 小时的测试。

本机验证产物：`.dev_sim_data/validations/live-2026-11-23T05-37-28-630Z-6454d34f/`，包括 `commands.jsonl`、`summary.json`、`acceptance.json`、`directory-audit.json`。发布包、完整性清单和上传响应位于 `.dev_sim_data/releases/0.2.0/`。这些运行数据不纳入 Git 或 npm 包。
