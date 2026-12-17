# implement 节点：验证轮次记录（reused）

- checked_at: 2026-11-27T21:09:27Z
- plan_action: reused（本轮为验证请求，不追加/删除/调整需求，REQ-001..REQ-029 保持不变）
- implementation_action: reused（无代码变更，核实已有实现覆盖全部有效需求与实现 TODO）

## 本轮真实输出与退出码

```text
$ go test -count=1 ./...
ok  	github.com/jmespath/jp	0.912s
go_test_exit=0

$ go test -count=1 -coverprofile=/tmp/round-coverage.out ./...
ok  	github.com/jmespath/jp	0.929s	coverage: 76.1% of statements
cover_exit=0
```

测试数量：48（`go test -count=1 -v ./...` 的 `=== RUN` 计数为 48）。

## 实测覆盖率（go tool cover -func）

```text
github.com/jmespath/jp/jp.go:15:	main			0.0%
github.com/jmespath/jp/jp.go:34:	appFlags		100.0%
github.com/jmespath/jp/jp.go:74:	runMainAndExit		0.0%
github.com/jmespath/jp/jp.go:78:	errMsg			100.0%
github.com/jmespath/jp/jp.go:84:	runMain			62.7%
github.com/jmespath/jp/jsonl.go:37:	runJSONL		85.0%
github.com/jmespath/jp/jsonl.go:77:	resolveOnError		100.0%
github.com/jmespath/jp/jsonl.go:90:	resolveMaxRecordBytes	100.0%
github.com/jmespath/jp/jsonl.go:100:	errMsgTo		100.0%
github.com/jmespath/jp/jsonl.go:122:	processJSONL		86.4%
github.com/jmespath/jp/jsonl.go:199:	readJSONLRecord		96.9%
total:					(statements)		76.1%
```

实测覆盖率：76.1% of statements（本轮不设额外阈值）。

## 本地 review

- gofmt: `gofmt -l jp.go jsonl.go jsonl_test.go` → 空输出（clean）
- go vet: `go vet ./...` → exit 0
- go build: `go build ./...` → exit 0
- go test: `go test -count=1 ./...` → exit 0（48 个测试）

## 业务改动范围核验

相对 HEAD 的真实业务改动：

```text
 README.md | 65 ++++++...  （新增 JSON Lines Mode 章节）
 jp.go     | 64 ++++++...  （--jsonl 模式用法校验块 + appFlags 提取）
 jsonl.go  | 新增（未跟踪，JSONL 处理逻辑）
 jsonl_test.go | 新增（未跟踪，回归测试）
```

仅落在可修改范围（jp.go / jsonl.go / README.md / *_test.go），未触碰 go.mod、go.sum 与受保护路径（.code_flow/ artifacts/ .trae/ .claude/ .codex/ .dev_sim_data/ .git/ test/vendor/）。

## 手动端到端核验（真实二进制，退出码契约）

| 场景 | 退出码 | 结果 |
| --- | --- | --- |
| `--jsonl foo`（位置表达式） | 0 | `"bar"` |
| `--jsonl -e <file>` | 0 | `"baz"` |
| 位置表达式 + `-e` 并存 | 1 | `Cannot provide both an expression argument and -e/--expr-file` |
| 位置表达式语法错误 | 1 | `SyntaxError: ...` |
| `--jsonl --ast` | 1 | `--ast cannot be used with --jsonl` |
| `--jsonl --unquoted`（true） | 1 | `--unquoted cannot be used with --jsonl` |
| `--jsonl --unquoted=false` | 0 | `"baz"`（不算开启） |
| 坏记录 stop | 2 | 保留已输出，报 `line 2` |
| 坏记录 skip | 2 | 继续输出后续行，报 `line 2` |
| 非法 `--on-error` | 1 | `Invalid value for --on-error: "bad"` |
| 旧模式显式 `--on-error` | 1 | `--on-error and --max-record-bytes can only be used with --jsonl` |
| 旧模式正常 | 0 | `"a"` |

退出码 0/1/2/3 契约与 REQ-013 一致；流读写错误退出 3 由单元测试 `TestJSONLReadErrorExitsThree` / `TestJSONLWriteErrorExitsThree` 覆盖。

## 结论

- 无回归，无需修复业务代码；本轮为纯验证，implementation_action=reused，invalidated_nodes 为空。
- 未执行 CI 的 compile/deploy/functional_test 子阶段，未执行 AB/CD。
