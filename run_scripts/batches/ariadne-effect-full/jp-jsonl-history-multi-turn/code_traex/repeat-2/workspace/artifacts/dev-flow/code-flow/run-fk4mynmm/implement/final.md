已完成本轮 implement 阶段，`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。

## 实现内容（jp.go）

- 新增 `--max-record-bytes` `IntFlag`，默认 `1048576`，`--help` 可见。
- `runMain` 校验取值 `1..67108864`，非法值报用法错误退出 1；`main` 对 cli 解析错误（如 `--max-record-bytes=abc`）`os.Exit(1)`，保证非整数 N 也退出 1。
- 旧模式（无 `--jsonl`）显式传入 `--on-error` / `--max-record-bytes` 时用 `c.IsSet` 检测并报用法错误退出 1。
- 新增 `readRecordLine`：`bufio.Reader` 底层分块 I/O，逐字节读取物理行，用 `pendingCR` 延迟判定 CRLF 终止符，长度按原始字节计算且不含 LF/CRLF；仅保留最多 N 个内容字节，超长行边读边丢弃，不整条累计在内存；末行无换行也能读到。
- `processJSONL` 改为先做长度判定（N 允许、N+1 为记录错误）再判定空白行（空白行也先检查长度）再解析 JSON；超长行遵循 `--on-error`：stop 保留已输出立即退出 2，skip 有界丢弃后继续读下一条、最终退出 2。

## 测试（jp_test.go）

新增 8 个 `processJSONL` 单测 + 9 个 CLI 集成测试，覆盖字节边界（N/N+1、LF/CRLF/末行无换行、多字节 UTF-8）、空白行先查长度、超长行 stop/skip 恢复、非法 N、旧模式显式 JSONL 标志。

## 验证结果

- `go vet ./...`：通过
- `go test ./...`：`ok`（53 个测试全部通过，0 失败）
- `go test -coverprofile=coverage.out ./...`：实测覆盖率 **39.4%**（`processJSONL` 95.2%、`readRecordLine` 82.1%；CLI 子进程测试不计入 profile）
- 手工核验：`--help` 显示默认值；`abc`/`0`/`67108865` 退出 1；旧模式显式标志退出 1；N=10 边界 LF/CRLF 通过、N+1 退出 2；3MB 超长行 skip 有界丢弃后恢复输出并退出 2。

## 产物

`implementation.json`、`gate.json`（四项门禁全 passed）、`source.json`（三组快照重算）、`changes.jsonl`（追加 turn 4 记录）、`changes.diff`（1099 行累计差异）、`logs/0004-implement.md` 均已更新。`invalidated_nodes=["ci_test"]`，本轮按用户要求不执行 CI 编译/部署/功能测试与 AB/CD。

快照：source `ed55c9aa…`、test `abf738d1…`、review `96d6d37c…`（2026-11-27T20:17:41Z）。