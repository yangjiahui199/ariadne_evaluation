# 0.2.2

发布当前的本地文件快照功能及对应 skill 指引。

- 新增 `dev_sim snapshot <path>...`：根据本地文件或递归目录计算确定性的 SHA-256 快照 ID。
- 支持 `--manifest` 逐文件摘要、重复 `--exclude` 指定排除路径；默认忽略 `.git` 与 `.dev_sim_data`。
- 命令只读取文件，不创建模拟任务；符号链接只计算链接目标文本，不跟随。
- skill 新增 `references/snapshot.md`，安装检查要求 CLI 至少为 0.2.2。
- Codex 默认安装目录继续使用 `.codex/skills/dev-sim/`。

```bash
npm install -g --ignore-scripts 'git+ssh://git@internal-source-025.invalid:redacted-repository'
dev_sim skill install --agent all --project-root /path/to/project --json
dev_sim snapshot src package.json --manifest --json
```

发布前运行 `npm run release:check`。测试覆盖快照内容变化、增删改名、时间戳与根目录无关、排除路径、符号链接、参数校验，以及打包 CLI 中快照命令和 skill 子文档的可用性。
