# Unit Test — 最终 CI 轮第二条 UT 命令（构建后）

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

`0`（期望 0）

## 结果

- stdout：`ok  	github.com/fatih/color	0.004s`
- stderr：空

## 覆盖情况

`go test -count=1 ./...` 全部用例 PASS；`go test -count=1 -coverprofile=... ./...` 输出 `coverage: 91.6% of statements`。回归用例（`TestColor_Fprint_BytesCount`、`TestColor_Fprintf_BytesCount`、`TestColor_Fprint_WriteError`、`TestColor_Fprintf_WriteError` 及 17 个子用例）在构建前 attempt 0009 已逐项核验全部 PASS，构建后未改动源码/测试，结果一致。

未跳过旧用例、未放松既有断言、未使用真实外部服务。

## 覆盖率

- 语句覆盖率：`91.6%`（`go test -cover`：`coverage: 91.6% of statements`；`go tool cover -func` total `91.6%`）
- 关键函数：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%
- 阈值：plan.constraints.coverage 无显式行覆盖率阈值要求，如实上报真实覆盖率，coverage_passed=true

## 结论

通过。构建后第二条 UT 命令退出码 0，全部既有与新增用例 PASS。
