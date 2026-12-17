# 0.2.1

修正 Codex 的默认项目级 skill 安装目录为 `.codex/skills/dev-sim/`。

- `--agent codex` 和 `--agent all` 均使用 `.codex/skills/dev-sim/`。
- `codex-legacy` 保留为 codex 的兼容别名；同时指定两个名称只安装一次。
- 安装器不会创建 `.agents`，也不会删除或覆盖已有 `.agents` 内容。
- skill、help、README、bootstrap 最低版本及打包测试同步更新。
- 已发布的 `v0.2.0` tag 保持原样，使用新 tag `v0.2.1` 安装此修正。

```bash
npm install -g --ignore-scripts 'git+ssh://git@internal-source-024.invalid:redacted-repository'
dev_sim skill install --agent codex --project-root /path/to/project --json
```

回归覆盖 Codex 与 all 目录、别名去重、保留已有 `.agents` 内容、`.codex` symlink 拒绝，以及从打包 CLI 安装后的目录检查。
