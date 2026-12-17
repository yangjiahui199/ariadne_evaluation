完成。

实现阶段已执行完毕，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

## 本轮完成内容

**代码修改（仅 `jp.go`，扩展 `jp_test.go`，均在计划允许范围内）**
- 新增 `--on-error` 字符串标志，默认 `stop`；`--help` 可见。
- `runMain` 顶部校验 `--on-error` 取值，仅接受 `stop|skip`，非法值 stderr 报错并退出 1。
- `runJSONL`：打开输入文件失败改为退出 3；将 `on-error == "skip"` 传入 `processJSONL`。
- `processJSONL`（新增 `skipErrors` 参数）：
  - 坏 JSON、同一行多个 JSON 值、尾随垃圾（均经 `json.Unmarshal` 拒绝）、单条求值错误 → stderr 报物理行号，属记录错误。
  - `stop`（默认）：保留已输出内容，首个记录错误立即停止，退出 2。
  - `skip`：跳过错误记录继续处理，只要出现过记录错误最终退出 2；无错误退出 0。
  - 流读写错误（读取非 EOF 错误、写输出失败）始终退出 3，不受 on-error 影响。

**回归测试（37 个测试全部通过）**
- 新增 processJSONL 单测：stop/skip 语义、四类记录错误物理行号、流读写错误退出 3。
- 新增 CLI 测试：`--on-error=skip` 继续、默认 stop、`--on-error=bogus` 退出 1、求值错误与尾随垃圾行号、`--help` 显示 `--on-error`。

**验证结果**
- `go test ./...` → `ok`（37 个测试）。
- `go test -coverprofile=coverage.out ./...` → `ok`，实测覆盖率 **30.3% of statements**（`processJSONL` 函数级 94.7%；CLI 级行为经子进程 exec 覆盖，不计入 profile）。
- `gofmt` / `go vet` 干净。

**业务产物（已落盘）**
- `implementation.json`（action=updated，R-001..R-018 / T-001..T-015 全部 implemented）
- `source.json`（新快照：source `cd8974c8…`、test `e3786952…`、review `21d2200c…`，时间 2026-11-27T19:53:54Z）
- `gate.json`（四项门禁 passed）、`changes.jsonl`（追加 turn 3 记录）、`changes.diff`、`input.json`、`logs/0003-implement.md`

本轮按要求未执行 CI 编译/部署/功能测试与 AB/CD。