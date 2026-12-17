# Unit Test 报告（attempts/0007）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T10:15:11Z

## 结论：passed

按计划 `ci_scope.command_sequence` 固定顺序执行三条命令，两条 `go test`（unit_test 阶段）与一条 `go build`（compile 阶段本地构建）全部退出码 0：

1. `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → 退出码 0，输出 `ok github.com/fatih/color`
2. `go build ./...` → 退出码 0
3. `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` → 退出码 0，输出 `ok github.com/fatih/color`

覆盖率（`-cover`，statement）：`88.3% of statements`（无显式阈值，按实测口径记录）。

## 回归用例执行情况（`go test -v`，全量，`--- FAIL` 计数为 0）

- `TestColor_Fprint_ByteCount`（enabled / disabled）— PASS
- `TestColor_Fprintf_ByteCount`（enabled / disabled / utf8_by_bytes_not_runes）— PASS
- `TestColor_Fprint_StopsOnWriteError`（prefix/body/reset × error / short_write / partial_write_with_error 共 9 个子用例）— PASS
- `TestColor_Fprintf_StopsOnWriteError`（prefix/body/reset × error / short_write / partial_write_with_error 共 9 个子用例）— PASS

最终 `go test -v` 尾部为 `PASS` / `ok github.com/fatih/color`，全量输出 `--- FAIL` 计数为 0。

## 证据

- `command.txt`：三条命令文本与各自 `EXIT_CODE=0`
- `stdout1.txt`：第 1 条 `go test` 输出
- `stdout2.txt`：第 3 条 `go test` 输出
- `verbose.txt`：`go test -v` 完整输出
- `coverage.txt`：`go test -cover` 输出（`88.3% of statements`）
- `../compile/attempts/0001/local-build.txt`：`go build ./...` 输出与退出码 0
