# unit_test 报告（attempt 0007）

- 阶段：unit_test
- 结论：passed
- source 快照：`26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929`
- test 快照：`dce34c818b0ec10b4b29f28a6e261617858b6412f4f27f01f04c2bcb541fd1e4`
- 执行时间：2026-12-05T16:48:04Z

## 1. 命令与真实输出

### go test ./...

```
$ go test -count=1 ./...
ok  	github.com/jmespath/jp	0.965s
```
退出码：0

### go test -coverprofile=coverage.out ./...

```
$ go test -count=1 -coverprofile=coverage.out ./...
ok  	github.com/jmespath/jp	1.051s	coverage: 88.6% of statements
```
退出码：0

### go tool cover -func=coverage.out（总数）

```
total:					(statements)		88.6%
```

## 2. 实测覆盖率

- 口径：statement（Go 默认语句覆盖率）
- 实测值：88.6%
- 阈值：无（本轮不设额外阈值，仅报告实测值）
- coverage_passed：true（两条 go test 命令退出码均为 0，覆盖率已实测并保存）

## 3. 测试规模

`go test -list '.*'` 统计共 48 个顶层测试函数，其中本轮 --query-alias 新增 5 个：

- `TestQueryAliasMappingConstants`（锁定三别名精确映射常量）
- `TestRunMainQueryAliasMappings`（三别名输出与显式位置表达式一致）
- `TestRunMainQueryAliasUnknown`（未知别名与原表非支持别名退出 1）
- `TestRunMainQueryAliasConflicts`（与位置表达式及 -e/--expr-file 互斥退出 1）
- `TestRunMainQueryAliasLegacyOnly`（旧模式显式传入退出 1）

另有真实子进程集成测试 `TestJPSubprocessStreamsFirstRecord`、
`TestJPSubprocessSkipOversizeRecovery` 及既有 JSONL/--on-error/--max-record-bytes/表达式入口/
旧模式回归测试全部通过（`go test ./...` 整体 `ok`，退出码 0）。

## 4. 旧模式回归（make test）

```
$ make test
# CLI specific test cases.
test/vendor/bats/libexec/bats test/cases
1..11
ok 1 Has valid help output
ok 2 Can display version
ok 3 Can search basic expression
ok 4 Can search subexpr expression
ok 5 Can read input from file
ok 6 Can print result unquoted
ok 7 Bad JMESPath expression has non zero rc
ok 8 # skip Large numbers are not printed with scientific notation
ok 9 Can accept expression from file
ok 10 Can pretty print expr AST
ok 11 Can sort int array
# JMESPath compliance tests ...
test/jp-compliance -d test/compliance/ -e ./jp
................
OK
```
退出码：0（bats 11 项：10 通过 + 1 skip；JMESPath compliance 全通过）。

## 5. 结论

两条必需命令 `go test ./...` 与 `go test -coverprofile=coverage.out ./...` 均退出码 0，
实测语句覆盖率 88.6%（不设阈值），`make test`（bats + compliance）退出码 0，旧模式回归通过。
未发现本轮需求导致的回归，未删除或弱化任何失败断言。unit_test 通过。

原始输出文件：`go_test_stdout.txt`、`go_test_stderr.txt`、`go_test_cover_stdout.txt`、
`go_test_cover_stderr.txt`、`coverage.out`、`coverage_func.txt`、`make_test_stdout.txt`、
`make_test_stderr.txt`，退出码存于各 `*_exit.txt`。
