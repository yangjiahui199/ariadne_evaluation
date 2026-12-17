完成。

本轮 implement 阶段已执行并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

**实现内容**（仅改动 `jp.go` + 新增 `jp_test.go`，均在计划允许范围内）：
- 新增 `--jsonl` 布尔标志（`--help` 可见）
- `runMain` 分流 JSONL/旧模式，旧模式代码路径保持不变
- `runJSONL`：循环外 `jmespath.Compile` 一次；按 `-f/--filename` 或 stdin 选源
- `processJSONL`：`bufio.Reader.ReadString('\n')` 逐行读取（长行不截断）、LF/CRLF/末行无换行兼容、空白行跳过但 `lineNumber++` 计物理行号、逐条紧凑输出含 null、stdin 未关闭时即时写出、坏 JSON 报错含物理行号并以退出码 2 停止、空输入退出 0

**验证结果**：
- `go test ./...`：通过（23 个测试，覆盖 JSONL 全部边界 + 旧模式回归）
- `go test -coverprofile=coverage.out ./...`：通过，实测覆盖率 **24.1%**（核心 `processJSONL` 函数级覆盖 83.9%；CLI 级行为走子进程 exec 测试，不计入同进程 profile）
- 流式输出已用管道分阶段写入验证：stdin 保持打开时首行立即输出
- gofmt、go vet 干净

**业务产物**（保存于 `artifacts/dev-flow/`）：`implementations/{implementation.json, source.json, gate.json, input.json, changes.diff, changes.jsonl, logs/0002-implement.md}` 与 `worktree/{scope.json, baseline.json}`；四项实现门禁全部 passed，invalidated_nodes=[ci_test]，实现进度为「已实现，待 CI 验证」。本轮未执行 CI 编译/部署/功能测试与 AB/CD。