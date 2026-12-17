# unit_test 报告（本地 UT，attempt 0005）

- 阶段：unit_test（对当前代码：`color.go` 写入方法与 `color_test.go` 新增 `failOnWriteWriter` 及 `TestColor_Fprint/Fprintf_WriteOrderErrorPropagation` 回归的全量测试）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/command.txt`
- 退出码：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/exit-code.txt`（`0`）
- 全量 verbose 输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0005/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.004s
```

全量 `-v` 运行共 20 个顶层 `TestXxx` 全部 PASS，无 `SKIP`、无 `FAIL`、无 `panic`。既有用例（`TestColor`、`TestNoColor`、`TestNoColor_Env`、`TestRGB`、`TestIssue206_*`、`TestIssue218`、`TestColor_Fprintln_Newline` 等）全部保留并通过，未加 `t.Skip`、未放松或删除断言。

## 新增回归被指定命令实际发现并运行（AC-16 / AC-17 / AC-19）

定向 verbose 运行（原始输出见 `test-writeorder.txt`）确认 `TestColor_Fprint_WriteOrderErrorPropagation` 与 `TestColor_Fprintf_WriteOrderErrorPropagation` 两个新增顶层测试及其 12 个子测试被 `go test` 实际发现并执行、全部 PASS：

```text
--- PASS: TestColor_Fprint_WriteOrderErrorPropagation
    --- PASS: .../prefix_error
    --- PASS: .../body_error
    --- PASS: .../reset_error
    --- PASS: .../body_error_disabled_NO_COLOR
    --- PASS: .../body_error_disabled_global_NoColor
    --- PASS: .../body_error_disabled_DisableColor
--- PASS: TestColor_Fprintf_WriteOrderErrorPropagation
    --- PASS: .../prefix_error
    --- PASS: .../body_error
    --- PASS: .../reset_error
    --- PASS: .../body_error_disabled_NO_COLOR
    --- PASS: .../body_error_disabled_global_NoColor
    --- PASS: .../body_error_disabled_DisableColor
```

覆盖矩阵：

- 两个入口：`Color.Fprint` 与 `Color.Fprintf`。
- 两种颜色场景：启用（显式 `NoColor=false`）与关闭（`NO_COLOR` 非空、全局 `NoColor=true`、`DisableColor()` 三种方式）。
- 每阶段写入错误：`failOnWriteWriter` 按 Write 调用次序失败——第 1 次 Write（前缀）返回部分 2 字节 + sentinel、第 2 次（正文）返回部分 1 字节 + sentinel、第 3 次（复位）返回部分 2 字节 + sentinel；关闭颜色时仅单一正文片段在第 1 次 Write 失败。
- 验证『按第一个写入错误停止并返回累计字节、出错后不再写后续片段』：断言返回 err 身份（`errFailOnWrite`）、累计 n（2/6/9，关闭颜色时 1）与实收字节（`"\x1b["` / `"\x1b[31mh"` / `"\x1b[31mhi\x1b["` / `"h"`），并断言底层 Writer 收到的 Write 调用次数等于失败点（`fw.calls == failOn`），即错误后无后续片段写入。

对应 AC-10~AC-15（前缀/正文/复位三阶段错误传播与累计 n）、AC-17（故障 Writer 按第 1/2/3 次 Write 失败、两入口覆盖）、AC-19（关闭颜色单一正文片段错误、三种禁用方式 × 两入口）。

补充：`TestColor_Fprint_ErrorPropagation` / `TestColor_Fprintf_ErrorPropagation`（按累计字节失败的 `failingWriter`，原始输出见 `test-errors.txt`）与字节计数用例 `TestColor_Fprint_ByteCount` / `TestColor_Fprintf_ByteCount`（原始输出见 `test-bytecount.txt`）同样全部 PASS。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.006s	coverage: 90.8% of statements
```

- statement coverage：**90.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法：`Fprint` 100.0%、`Fprintf` 100.0%、`SetWriter` 100.0%、`UnsetWriter` 100.0%、`countingWriter.Write` 85.7%。`Write` 的 85.7% 对应“错误后拒绝后续写入”分支（`return 0, cw.err`）未直接命中——该分支为内部兜底，主路径由 `Fprint`/`Fprintf` 的显式提前返回保证，符合实现语义。
- 计划 `coverage_threshold=null`，无阈值要求；此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。新增的 `TestColor_Fprint/Fprintf_WriteOrderErrorPropagation` 回归确被 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 实际发现并运行，两入口、启用/关闭颜色、前缀/正文/复位各阶段的『按第一个写入错误停止并返回累计字节』语义均被覆盖并通过。
