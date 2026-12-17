# unit_test — Fprint/Fprintf 公开 GoDoc/兼容示例 + Example 回归用例 UT 结果

## 命令（plan.json build_test 规定）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

```
0
```

## 结果（原始输出）

```
ok  	github.com/fatih/color	0.011s
```

## 覆盖率（真实测量，plan.json 未规定覆盖率阈值）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=... ./...
ok  	github.com/fatih/color	0.007s	coverage: 87.1% of statements
total:	(statements)	87.1%
```

- `countingWriter.Write`（color.go:255）100.0%，`Color.Fprint`（color.go:281）100.0%，`Color.Fprintf`（color.go:336）100.0%。
- 完整 per-function 报告见 `coverage_func.txt`；原始 profile 见 `coverage.out`。
- 覆盖率口径为 `go test -coverprofile` 真实测量的 statements 覆盖率，仅报告实测值；plan.json 未规定阈值，不伪造「达标」。

## 用例（`go test -list 'Test|Example'`，40 个顶层入口全部 PASS，0 FAIL，0 SKIP）

- Test 函数 36 个：TestColor、TestColorEquals、TestNoColor、TestNoColor_Env、Test_noColorIsSet、TestColorVisual、TestNoFormat、TestNoFormatString、TestColor_Println_Newline、TestColor_Sprintln_Newline、TestColor_Fprintln_Newline、TestIssue206_1、TestIssue206_2、TestIssue218、TestRGB，以及新增 Fprint/Fprintf 系列（EnabledByteCount、DisabledLocal、DisabledGlobal、ErrorPrefix、ErrorBody、ErrorReset、ErrorPartialPrefix、ErrorPartialBody、ErrorPartialReset、DisabledBodyError、Fprintf_ComplexFormatMatchesFmt）。
- Example 函数 4 个（本轮新增，均带 `// Output:`，由 go test 实际运行并通过）：
  - `ExampleColor_Fprint`：启用颜色 n=14=buf.Len()。
  - `ExampleColor_Fprint_disabled`：禁用颜色 n=5=buf.Len()。
  - `ExampleColor_Fprint_error`：错误即停 n=2、err=sentinel、writes=1。
  - `ExampleColor_Fprintf`：复杂格式 n=17、UTF-8「你好」按字节 n=15。

## 全量回归

`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -v ./...`：36 个顶层 Test 函数 + 4 个 Example 函数全部 PASS，0 FAIL，0 SKIP，退出码 0。既有用例未跳过、未削弱断言，全部真实执行；无真实外部服务依赖。
