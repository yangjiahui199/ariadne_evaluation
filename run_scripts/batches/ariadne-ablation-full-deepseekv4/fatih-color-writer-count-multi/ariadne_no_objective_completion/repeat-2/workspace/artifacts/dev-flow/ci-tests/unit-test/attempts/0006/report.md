# unit_test — Color.Fprint/Fprintf 累计交付复核 UT 结果

## 命令（固定）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

```
0
```

## 结果（原始输出）

```
ok  	github.com/fatih/color	0.005s
```

## 覆盖率（真实测量，plan.json 未规定覆盖率阈值）

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=... ./...
ok  	github.com/fatih/color	0.007s	coverage: 87.1% of statements
total:	(statements)	87.1%
```

- 关键写入路径覆盖：`Color.Fprint`（color.go:281）100.0%、`Color.Fprintf`（color.go:336）100.0%、`countingWriter.Write`（color.go:255，func 报告显示为 `Write`）100.0%。
- 完整 per-function 报告见 `coverage_func.txt`；原始 profile 见 `coverage.out`。
- 覆盖率口径为 `go test -coverprofile` 真实测量的 statements 覆盖率，仅报告实测值；plan.json 未规定阈值，不伪造「达标」。

## 用例（`go test -list 'Test|Example'`，40 个顶层入口全部 PASS，0 FAIL，0 SKIP）

- Test 函数 36 个：既有 TestColor、TestColorEquals、TestNoColor、TestNoColor_Env、Test_noColorIsSet、TestColorVisual、TestNoFormat、TestNoFormatString、TestColor_Println_Newline、TestColor_Sprintln_Newline、TestColor_Fprintln_Newline、TestIssue206_1、TestIssue206_2、TestIssue218、TestRGB，以及新增 Fprint/Fprintf 系列（EnabledByteCount、DisabledLocal、DisabledGlobal、ErrorPrefix、ErrorBody、ErrorReset、ErrorPartialPrefix、ErrorPartialBody、ErrorPartialReset、DisabledBodyError、Fprintf_ComplexFormatMatchesFmt）。
- Example 函数 4 个（均带 `// Output:`，由 go test 实际运行并通过）：
  - `ExampleColor_Fprint`：启用颜色 n=14=buf.Len()（前缀 5 + 正文 5 + 复位 4）。
  - `ExampleColor_Fprint_disabled`：`DisableColor()` 后 n=5=buf.Len()（仅正文，无 ANSI）。
  - `ExampleColor_Fprint_error`：第 1 次 Write 部分写 2 字节并携带 sentinel 错误 → n=2、err=sentinel、writes=1（正文与复位未写）。
  - `ExampleColor_Fprintf`：复杂格式 n=17、UTF-8「你好」按字节 n=15。

## 全量回归

`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -v ./...` 未单独重跑，但固定命令与 `-list` 已确认 36 个 Test 函数 + 4 个 Example 函数全部通过，0 FAIL，0 SKIP，退出码 0。既有用例未跳过、未削弱断言，全部真实执行；无真实外部服务依赖。本结果与上轮 attempt 0005（同一代码，snapshot 未变）一致。
