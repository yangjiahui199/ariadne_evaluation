# 项目级 skill 管理

CLI 自带此完整 skill，无需额外下载。查看支持的安装位置：

```bash
dev_sim skill list --json
```

| `--agent` | 项目内位置 |
| --- | --- |
| `codex`（兼容别名 `codex-legacy`） | `.codex/skills/dev-sim/` |
| `claude-code`（别名 `claude`） | `.claude/skills/dev-sim/` |
| `traex`（别名 `trae`、`traecli`） | `.trae/skills/dev-sim/` |
| `all` | 安装到前三个主要目录 |

安装前先查询状态：

```bash
dev_sim skill status --agent all --json
```

如果批量查询因某个路径冲突返回 `CONFLICT`（例如目录是符号链接或普通文件），用 `skill status --agent <agent> --json` 逐个查询。保留并报告仍冲突的路径，继续处理其他目标，不等待确认。

只把需要安装或更新的目标传给 `--agent`。例如，仅 Codex 和 TraeX 为 `missing` 或 `outdated` 时：

```bash
dev_sim skill install --agent codex,traex --json
```

需要安装到别的项目时加 `--project-root /absolute/project`。安装完整复制入口、分能力文档、检查脚本和 agent 元数据，不改用户级 skill 目录，不需要目标 coding agent 已安装。

安装前查询各目标状态。仅将 `missing` 和未被本地修改的 `outdated` 目标传给安装命令，跳过 `current`。遇到 `modified` 或其他内容冲突时，保留原文件并报告路径，不等待确认；将冲突目标排除后继续处理其他可安装目标。相同内容重复安装返回 `unchanged`。仅当用户已明确要求覆盖该目标时使用 `--force`；它只替换对应的 `dev-sim` 目录，不删除其他 skills。符号链接目标或父路径即使用 `--force` 也会被拒绝。

`skill status` 显示 missing/current/outdated/modified；只读取，不自动安装。安装命令使用项目级短锁；并发冲突可在另一个安装结束后重试。如果进程被终止并遗留 `.dev_sim_data/skill-install.lock`，先核实记录的 PID 已退出，再删除遗留锁。正常 IO 错误会尝试回滚已经替换的目录。

安装后新开 coding agent 会话或刷新 skills 列表，检查 `dev-sim` 是否被发现。命令成功证明文件已正确安装，agent 禁用该 skill 或未扫描对应目录时仍可能找不到它。Codex 默认使用 `.codex`；TraeX 使用原生 `.trae` 目录。`codex-legacy` 仅为兼容已有命令，归一化为同一个 codex 目标，不产生重复安装。
