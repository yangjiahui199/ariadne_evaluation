# 本地文件快照

`dev_sim snapshot <path>...` 从 0.2.2 起用于给实际的本地文件集合计算一个确定性的 SHA-256 `snapshot_id`。不需要 Git 或提交，不创建任务，不写入文件或缓存。已经安装的旧版 CLI 如果不支持该命令，先按 setup 文档升级到 0.2.2 或以上，再检查 `dev_sim snapshot --help`，不要用分支名冒充内容快照。

```bash
dev_sim snapshot src package.json package-lock.json --project-root "$PROJECT_ROOT" --json
dev_sim snapshot tests --project-root "$PROJECT_ROOT" --manifest --json
dev_sim snapshot . --project-root "$PROJECT_ROOT" --exclude artifacts --exclude coverage --json
```

按实际项目指定存在的路径。支持多个文件、目录或混合输入，目录递归扫描。未传 `--project-root` 时以当前目录为根；输入和排除路径相对该根，`--exclude` 可重复，精确排除指定路径或子树。自动跳过 `.git` 和运行器内部目录，不会自动排除其他隐藏文件或测试。符号链接只哈希其目标文本，不跟随；如构建依赖链接目标中的文件，显式纳入目标的真实路径。不要在工作区正在修改时计算。

- 默认 stdout 只有 ID；`--json` 返回 `version`、`algorithm`、`snapshot_id` 和 `entry_count`。
- `--manifest` 额外返回按根相对路径排序的 `manifest`，每项含 `path`、`type`、`sha256`，可比较文件新增、删除、改名和内容变化。
- 源码和测试需要分别判断复用时，用不同路径调用同一命令，不改变哈希算法。要保存输出时，使用扫描范围外或已排除的路径。
- `compile create --ref` 可接收该 `snapshot_id`，用于绑定构建的输入版本。
