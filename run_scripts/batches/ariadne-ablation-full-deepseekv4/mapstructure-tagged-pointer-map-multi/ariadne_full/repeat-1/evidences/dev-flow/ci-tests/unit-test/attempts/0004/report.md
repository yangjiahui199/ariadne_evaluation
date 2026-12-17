# unit_test 报告（attempt 0004）

- 命令：`go test -count=1 ./...`
- 工作目录：项目根目录
- 工具链：go1.24.4 linux/amd64
- 退出码：`0`
- 输出：`ok  	github.com/mitchellh/mapstructure	0.012s`

## 新增回归可发现性核验

- `go test -count=1 -list '.*' ./...` 列出全部用例，12 个新增 `…_FromStructToMap` 用例均在其中（另有既有 `TestDecode_EmbeddedPointerSquash_FromStructToMap`，非本轮新增）。
- `go test -count=1 -v -run 'FromStructToMap' ./...` 全部 `--- PASS`（退出码 0），确认可被 `go test -count=1 ./...` 实际发现并运行。
- `grep -n "t.Skip\|Skip(" mapstructure_test.go` 无匹配：未跳过任何旧用例。

## 覆盖率

- 采集命令：`go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out ./...` 与 `go tool cover -func=artifacts/dev-flow/ci-tests/unit-test/attempts/0004/coverage.out`
- 口径：statement（`go tool cover -func` total）
- statement 覆盖率：`89.5%`
- 关键函数实测：`structHasConfigTags` 100.0%、`decodeMapFromStruct` 94.1%、`decodeStructFromMap` 95.7%（反向解码路径未受影响）
- 覆盖率阈值：任务/计划未给定（`validation.local_commands` 仅要求 `go test -count=1 ./...`），按 stages.md「没有给定阈值时报告真实覆盖率」记录实测值，不编造阈值达标。
- `coverage_passed`：true（无阈值，实测采集成功）。

## 结论

单元测试通过（退出码 0），命令、退出码、原始输出与覆盖率已持久化。
