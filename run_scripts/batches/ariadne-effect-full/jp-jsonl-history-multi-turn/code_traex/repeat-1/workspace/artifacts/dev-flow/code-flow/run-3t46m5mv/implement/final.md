已完成本轮 implement 阶段。

实现内容（`--on-error=stop|skip`，默认 stop）：
- `jp.go`：新增 `--on-error` StringFlag（`Value: "stop"`），`--help` 展示 `(default: "stop")`。
- `jsonl.go`：新增 `resolveOnError` 校验（空值回退 stop，非法值退出 1）；`processJSONL` 增加 `onError` 参数，实现：
  - 记录错误（坏 JSON、同一行多个 JSON 值、尾随垃圾、单条求值错误）向 stderr 报物理行号；
  - stop：保留已输出、首错即停退出 2；skip：跳过继续、曾出现记录错误最终退出 2；
  - 流读/写错误始终停止退出 3；无错误退出 0。
- `jsonl_test.go`：补充 on-error 回归测试（skip 继续/退出 2、多值/尾随垃圾行号、求值错误退出 2、读错误退出 3、写错误退出 3、非法值退出 1、默认 stop 映射等），保留既有 JSONL 与旧模式用例。

验证结果：
- `go test -count=1 ./...` → `ok`
- `go vet ./...` → passed，`gofmt -l *.go` → clean
- `go test -coverprofile=coverage.out ./...` → 实测覆盖率 **40.2%**（无额外阈值；processJSONL 85.0%、resolveOnError/errMsgTo/errMsg 100%）
- CLI 手工核验全部场景通过（stop/skip/非法值/尾随垃圾/多值/求值错误/help 展示）。

产物已更新：`implementation.json`、`source.json`（三组快照已重算）、`gate.json`（四项门禁全 passed）、`changes.diff`、`changes.jsonl`、`logs/02-on-error.md`；固定结果文件已写入 `artifacts/dev-flow/implementations/result.json`，`conclusion=succeeded`。