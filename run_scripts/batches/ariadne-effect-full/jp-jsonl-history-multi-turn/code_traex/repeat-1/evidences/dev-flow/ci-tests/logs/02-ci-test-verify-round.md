# ci_test 验证轮次日志（attempt 0006）

- 时间：2026-11-27T21:13:38Z
- 性质：验证轮次，无代码变更（plan_action=reused / implementation_action=reused / ci_action=tested）。

## 需求与实现核对

核验累计有效需求 REQ-001..REQ-029 与真实实现一致：

- jp.go：--jsonl/--on-error/--max-record-bytes 开关；runMain 的 --jsonl 分支用法校验（--ast、实际开启的 --unquoted、位置表达式 + -e/--expr-file 双入口均退出 1；--unquoted=false 不报错）；旧模式显式传入 jsonl-only flag 退出 1。
- jsonl.go：runJSONL（表达式只编译一次）/resolveOnError/resolveMaxRecordBytes/processJSONL/readJSONLRecord（逐行、物理行号、空白行跳过、有界读取、超长判定、stop/skip、退出码 0/1/2/3）。
- jsonl_test.go：48 个测试，含 8 个表达式入口/组合校验测试与 2 个子进程级端到端测试。
- README.md：JSON Lines Mode 章节覆盖输入方式/流式输出/空白行/字节长度/stop-skip/退出码 0/1/2/3。

## 完整业务改动范围

- 修改：jp.go、README.md
- 新增：jsonl.go、jsonl_test.go
- 未改：go.mod、go.sum、test/vendor 及所有受保护路径
- review 快照相对基线 diff：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[README.md, jp.go]

## 本轮真实命令输出与退出码

- `gofmt -l jp.go jsonl.go jsonl_test.go` → 空输出，exit 0。
- `go vet ./...` → exit 0。
- `go build ./...` → exit 0。
- `go test ./...` → `ok  github.com/jmespath/jp  0.887s`，exit 0。
- `go test -coverprofile=coverage.out ./...` → `ok  github.com/jmespath/jp  0.888s  coverage: 76.1% of statements`，exit 0。
- `go test -count=1 -v ./...` → 48 PASS、0 FAIL、0 SKIP，exit 0。
- `make test` → bats 1..11 ok（test 8 为既有 skip），jp-compliance OK，exit 0。

## 覆盖率

- 实测覆盖率：76.1% of statements（不设额外阈值）。
- 逐函数：main 0.0%、appFlags 100.0%、runMainAndExit 0.0%、errMsg 100.0%、runMain 62.7%、runJSONL 85.0%、resolveOnError 100.0%、resolveMaxRecordBytes 100.0%、errMsgTo 100.0%、processJSONL 86.4%、readJSONLRecord 96.9%。

## 回归结论

未发现本次需求导致的回归；无需修复。compile/deploy/functional_test 与 AB/CD 本轮不执行。
