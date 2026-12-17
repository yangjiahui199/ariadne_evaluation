# Unit Test 报告（attempts/0006）

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T09:51:17Z

## 结论：passed

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：`0`
- 标准输出：`ok  github.com/fatih/color  0.004s`
- 覆盖率（`-cover`，statement）：`88.3% of statements`（无显式阈值，按实测口径记录）
- 覆盖率判定：`coverage_passed=true`（退出码 0，覆盖率为实测 88.3%）

## 回归用例执行情况（`go test -v`，全量，无 `--- FAIL`）

- `TestColor_Fprint_ByteCount`（enabled / disabled）— PASS
- `TestColor_Fprintf_ByteCount`（enabled / disabled / utf8_by_bytes_not_runes）— PASS
- `TestColor_Fprint_StopsOnWriteError`（prefix/body/reset × error / short_write / partial_write_with_error 共 9 个子用例）— PASS
- `TestColor_Fprintf_StopsOnWriteError`（prefix/body/reset × error / short_write / partial_write_with_error 共 9 个子用例）— PASS

最终 `go test -v` 尾部为 `PASS` / `ok github.com/fatih/color 0.005s`，全量输出 `--- FAIL` 计数为 0。

## 证据

- `command.txt`：命令文本与 `EXIT_CODE=0`
- `stdout.txt`：`go test` 非 verbose 输出
- `verbose.txt`：`go test -v` 完整输出
- `coverage.txt`：`go test -cover` 输出（`88.3% of statements`）
