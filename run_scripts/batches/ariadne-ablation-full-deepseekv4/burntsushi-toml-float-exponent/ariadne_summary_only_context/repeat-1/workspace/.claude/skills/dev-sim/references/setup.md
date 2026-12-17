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

CLI 可通过内部 Git 固定版本安装，仓库地址为 `git@internal-source-001.invalid:redacted-repository`。需要该仓库的 SSH 读取权限；安装后再次检查版本。

```bash
npm install --global --ignore-scripts 'git+ssh://git@internal-source-002.invalid:redacted-repository'
dev_sim --version --json
```

另一发行渠道是 ByteDance 内部 npm registry `https://internal-source-003.invalid`，包名 `dev-sim-cli`。Git tag 与 registry 上传是独立状态，先确认目标版本已在 registry 发布；不要从公共 registry 下载未知同名包。

```bash
npm view dev-sim-cli@0.2.9 version --registry=https://internal-source-003.invalid
npm install --global --ignore-scripts dev-sim-cli@0.2.9 --registry=https://internal-source-003.invalid
dev_sim --version --json
```

如果 registry 尚无目标版本、网络不可用或采用离线分发，使用已经确认的源码 checkout 或 npm tarball 路径安装：

```bash
npm install --global --ignore-scripts "$DEV_SIM_PACKAGE"
dev_sim --version --json
```

`DEV_SIM_PACKAGE` 必须是已存在的源码目录或 `.tgz` 文件的绝对路径。如果来源尚不明确，先定位用户提供的 dev_sim 仓库或安装包；没有可用来源时说明缺少安装源。没有 Node.js 时先安装 Node.js 22+。全局安装权限不足时，可安装到有写权限的 prefix 并把该 prefix 的 bin 加入 PATH。无需构建，也没有第三方运行时依赖。

源码 checkout 也可直接运行 `node /absolute/path/to/dev_sim/bin/dev_sim.js ...`；使用这一入口时，后续文档中的 `dev_sim` 都应替换为该调用形式。

`dev_sim doctor --json` 只验证已保存的任务数据和日志，不修改项目文件。
