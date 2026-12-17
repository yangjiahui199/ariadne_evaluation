# implement 日志：--max-record-bytes=N 与超长记录有界处理

- 时间：2026-11-27T20:03:03Z（UTC）
- 计划：plan-0001（requirement-plans/plan.json）
- 动作：updated（在既有 JSONL + on-error 实现上追加 --max-record-bytes 能力）

## 实现要点

- jp.go：新增 `--max-record-bytes` IntFlag（默认 1048576）并提取 `appFlags()`；`main` 捕获 `app.Run` 错误使非法 N（flag 解析失败，如非整数）报 Incorrect Usage 并退出 1；`runMain` 非 `--jsonl` 分支用 `c.IsSet` 判定显式传入 `--on-error`/`--max-record-bytes` 报用法错误退出 1，未显式传入时旧模式行为不变。
- jsonl.go：新增常量与 `resolveMaxRecordBytes`（1..67108864 校验）；`runJSONL` 校验并传入 limit；`processJSONL` 改为有界读取：`readJSONLRecord` 按原始字节计长、剔除 LF/CRLF 终止符、长度 N 允许/N+1 记录错误、空白行先查长，至多保留 `maxRecordBytes+2` 原始字节、超出部分按 64KB 块流式丢弃（不整行缓存）；超长行 stop 退出 2、skip 有界丢弃后继续且最终退出 2。
- jsonl_test.go：新增字节边界、CRLF、空白行超长、超长 skip 恢复、有界内存、非法 N、resolveMaxRecordBytes、旧模式用法错误、旧模式默认不变等回归测试。

## 本地 review 与验证

- gofmt -l *.go：clean
- go vet ./...：passed
- go build ./...：passed
- go test ./...：ok（39 个测试全部通过）
- go test -coverprofile=coverage.out ./...：coverage 68.8% of statements
  - main 0.0%、appFlags 100.0%、runMainAndExit 0.0%、errMsg 100.0%、runMain 50.0%、runJSONL 50.0%、resolveOnError 100.0%、resolveMaxRecordBytes 100.0%、errMsgTo 100.0%、processJSONL 86.4%、readJSONLRecord 96.9%
- test/vendor/bats/libexec/bats test/cases：11/11 ok（旧模式/help/version 不回归）
- test/jp-compliance -d test/compliance/ -e ./jp：OK（旧单文档模式不回归）
- 手工 CLI：help 展示 --max-record-bytes (default 1048576)；非整数 N 报 Incorrect Usage 退出 1；N=0/-1/67108865 退出 1；旧模式显式 --on-error/--max-record-bytes 退出 1；旧模式默认不变；stop 超长行退出 2 且保留已输出；skip 超长行继续且最终退出 2；字节边界 N 允许/N+1 退出 2；CRLF 不计入长度。

## 快照

- source_snapshot：75757f5e07e063c5d4489ec91e1ed0e52479fbfd966988e47fdaffb71c4c3866（jp.go/jsonl.go/go.mod/go.sum）
- test_snapshot：62a733ed253d9e2349fc076284fcc4ad1c25ddec25d18a3e6c994aa6b218ba23（jsonl_test.go）
- review_snapshot：05cacd1333141a775599dc78c7a275b1ebcf149c69471f8809b885695df7fe25（. 根目录，排除 artifacts/coverage.out/.git/.dev_sim_data/jp/build）
- 生成时间：2026-11-27T20:02:07Z

## 结论

实现阶段四项门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部 passed；实现进度为“已实现，待 CI 验证”，invalidated_nodes=["ci_test"]。本轮未执行 CI compile/deploy/functional_test 与 AB/CD。
