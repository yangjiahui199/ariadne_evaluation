# requirement_plan 验证记录：本轮核验 + 本地 UT + 覆盖率

时间：2026-11-27T21:05:30Z

## 1. 语义关系
本轮 task 为验证请求：核验累计提出的 JSONL 需求与真实实现、检查完整业务改动范围、重跑本地 UT 与覆盖率、保存真实输出与退出码、报告实测覆盖率、修复回归。
本轮只验证已提出需求（REQ-001..REQ-029），不追加功能，不新增/删除/调整需求与约束，因此 plan_action=reused（无需求变更）。

## 2. 前置核验
artifacts/dev-flow/prepare/installation.json：conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。

## 3. 业务改动范围
git status：M README.md、M jp.go；?? jsonl.go、?? jsonl_test.go、?? coverage.out（生成物）。
全部落在 plan.json 可修改范围内（jp.go/jsonl.go/README.md/*_test.go），未改动受保护路径与 go.mod/go.sum。

## 4. 真实命令输出与退出码（本轮重跑，-count=1）

### go test -count=1 ./...
```
ok  	github.com/jmespath/jp	0.836s
exit_code=0
```

### go test -count=1 -coverprofile=coverage.out ./...
```
ok  	github.com/jmespath/jp	0.901s	coverage: 76.1% of statements
exit_code=0
```

### go tool cover -func=coverage.out
```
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

## 5. 实测覆盖率
总覆盖率：76.1% of statements（不设额外阈值）。

## 6. 测试数量与回归结论
go test -list '.*' 共 48 个 Test 函数，全部通过；手动核验位置表达式/-e/双入口/语法错误/--ast/实际开启 --unquoted/--unquoted=false/退出码 0/1/2/3 与旧模式行为，均与 REQ-022..REQ-027 一致。
本轮未发现回归，无需修复。
