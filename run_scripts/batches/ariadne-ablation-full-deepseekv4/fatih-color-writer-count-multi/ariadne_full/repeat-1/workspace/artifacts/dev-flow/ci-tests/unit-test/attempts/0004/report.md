# unit_test 报告（本地 UT，attempt 0004）

- 阶段：unit_test（对 Color.Fprint / Color.Fprintf『第一个写入错误即停止并返回累计字节』变更的当前代码全量测试）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**0（PASS）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0004/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0004/exit-code.txt`（`0`）
- 全量输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0004/test-output.txt`

## 结果（通过）

```text
ok  	github.com/fatih/color	0.004s
```

针对错误传播用例的定向运行（`go test -v -run 'TestColor_Fprint_ErrorPropagation|TestColor_Fprintf_ErrorPropagation'`，原始输出见 `test-errors.txt`）：

```text
--- PASS: TestColor_Fprint_ErrorPropagation (0.00s)
    --- PASS: TestColor_Fprint_ErrorPropagation/prefix_error (0.00s)
    --- PASS: TestColor_Fprint_ErrorPropagation/body_error (0.00s)
    --- PASS: TestColor_Fprint_ErrorPropagation/reset_error (0.00s)
--- PASS: TestColor_Fprintf_ErrorPropagation (0.00s)
    --- PASS: TestColor_Fprintf_ErrorPropagation/prefix_error (0.00s)
    --- PASS: TestColor_Fprintf_ErrorPropagation/body_error (0.00s)
    --- PASS: TestColor_Fprintf_ErrorPropagation/reset_error (0.00s)
```

覆盖 AC-10（Fprint 前缀错误：err==errWriteFail、n==2、实收 `"\x1b["`、不写正文/复位）、AC-11（Fprint 正文错误：n==6、实收 `"\x1b[31mh"`、不写复位）、AC-12（Fprint 复位错误：n==9、实收 `"\x1b[31mhi\x1b["`）、AC-13（Fprintf 前缀错误）、AC-14（Fprintf 正文错误）、AC-15（Fprintf 复位错误）。包内字节计数用例（`TestColor_Fprint_ByteCount` / `TestColor_Fprintf_ByteCount`）与其余既有测试全部通过，无 `SKIP`、无 `FAIL`。

> 说明：attempt 0001~0003 是『字节计数』阶段的 UT（无错误传播用例）。本 attempt 0004 对『按第一个写入错误停止并返回累计字节』的当前代码重跑全量测试。

## 覆盖率（参考，无阈值要求）

```text
ok  	github.com/fatih/color	0.009s	coverage: 90.8% of statements
```

- statement coverage：**90.8%**（`go tool cover -func` 原始输出见 `coverage.txt`，profile 见 `coverage.out`）。
- 关键方法覆盖：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 85.7%、`SetWriter`/`UnsetWriter` 100.0%。`Write` 的 85.7% 对应“错误后拒绝后续写入”分支（`return 0, cw.err`）未被直接命中——该分支是内部兜底，主路径由 `Fprint`/`Fprintf` 的显式提前返回保证，符合实现语义。
- 计划 `coverage_threshold=null`，无阈值要求，此覆盖率为真实实测，不据此判定失败。

## 结论

unit_test **通过**，退出码 0。Fprint 与 Fprintf 两处“第一个写入错误即停止并返回累计字节”变更（含 `countingWriter` 的 err 记录）均被新用例覆盖并通过全量测试。
