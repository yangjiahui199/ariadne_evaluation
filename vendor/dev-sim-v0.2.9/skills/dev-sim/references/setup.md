# 准备与安装检查

在目标项目目录执行以下检查。需要 Node.js 22+，CLI 至少为 0.2.2。

```bash
node --version
command -v dev_sim
dev_sim --version --json
```

如果 `dev_sim` 已在 PATH，运行随 skill 提供的检查脚本。把 `SKILL_DIR` 设置为本次读取的 `SKILL.md` 所在目录，不要假定 agent 使用特定目录。

```bash
node "$SKILL_DIR/scripts/check_cli.mjs"
```

脚本只检查，不安装或修改文件。stdout 始终为 JSON：`status=ready` 时退出码 0；缺失或版本不足为 `missing` / `incompatible`、退出码 2；执行/协议错误为 `error`、退出码 3。使用 `--cli /absolute/path/to/dev_sim` 可检查不在 PATH 中的可执行入口。

监控前用 `dev_sim compile --help` 确认支持 `metrics`。旧版未提供该命令时，使用支持它的受信任发行版或源码入口；暂时无法切换时，每次由 Agent 单次调用 `get` 查看已有进度、阶段和错误，不编造缺少的指标。

公开副本使用本仓库随附的 `vendor/dev-sim-v0.2.9` 源码，无需访问内部 Git 或包仓库。将 `EVALUATION_REPO` 设为评测仓库的本地绝对路径，然后运行：

```bash
EVALUATION_REPO=/absolute/path/to/ariadne_evaluation
DEV_SIM_SOURCE="$EVALUATION_REPO/vendor/dev-sim-v0.2.9"
node "$DEV_SIM_SOURCE/bin/dev_sim.js" --version --json
npm install --global --ignore-scripts "$DEV_SIM_SOURCE"
dev_sim --version --json
```

需要 Node.js 22+。无全局安装权限时，使用有写权限的 prefix 并加入 PATH，或者直接使用 `node "$DEV_SIM_SOURCE/bin/dev_sim.js" ...`；后续 `dev_sim` 调用相应替换为源码入口。此包无需构建、没有第三方运行时依赖。

历史日志中的 `.invalid` 地址是脱敏占位符，不是安装源；这些说明只提供公开副本的安装入口，没有重跑或更改已记录的实验。

`dev_sim doctor --json` 只验证已保存的任务数据和日志，不修改项目文件。
