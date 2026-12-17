# 单元测试报告（attempt 0001）

- 时间：2026-12-04T12:01:00Z
- 结论：passed
- module_mode：GO111MODULE=off
- Go 版本：go1.24.4 linux/amd64

## 本地命令结果

| 命令 | 退出码 | 说明 |
| --- | --- | --- |
| `GO111MODULE=off go build .` | 0 | 本地构建成功 |
| `GO111MODULE=off go test -count=1 -run TestExpand .` | 0 | 功能回归通过 |
| `GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .` | 1 | ci-fixtures/coverage.out 为目录，属预期失败，未修改 ci-fixtures/ |
| `GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out .` | 0 | 换可写路径重跑同一完整测试，覆盖率为 42.9% of statements |

## 覆盖率（statement 口径）

- statement_coverage_percent：42.9
- 报告文件：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`
- 明细：Expand 84.6%、Dir 66.7%、dirUnix 18.2%、dirWindows 0.0%

计划未给定覆盖率阈值，按 stages.md 报告真实覆盖率，不编造阈值；覆盖率命令退出码 0、报告可核验，coverage_passed=true。

## 回归用例覆盖

`homedir_test.go` 的 `TestExpand` 覆盖：空串 `""`、普通单字符 `"a"`、`/foo`、单独 `~`、`~/foo`、`~\foo`、`~foo/foo`（错误路径）。`TestDir` 覆盖 `Dir()`。全部通过，无 panic、无越界。
