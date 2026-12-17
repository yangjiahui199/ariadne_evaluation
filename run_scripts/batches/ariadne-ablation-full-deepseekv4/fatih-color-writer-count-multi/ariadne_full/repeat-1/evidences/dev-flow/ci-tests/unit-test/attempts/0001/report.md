# unit_test 报告（本地 UT，attempt 0001）

- 阶段：unit_test（对 implement 阶段落地代码的首次本地 UT）
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：**1（FAIL）**

## 命令

```bash
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 命令文本保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/command.txt`
- 退出码保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/exit-code.txt`（`1`）
- 完整输出保存：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/test-output.txt`

## 结果（失败）

关键失败片段：

```text
--- FAIL: TestColor_Fprint_ByteCount (0.00s)
    --- FAIL: TestColor_Fprint_ByteCount/enabled_multiple_attributes (0.00s)
        color_test.go:536: Fprint() wrote "\x1b[31;1mhi\x1b[0m", want "\x1b[1;31mhi\x1b[0m"
FAIL
FAIL	github.com/fatih/color	0.004s
FAIL
```

## 诊断

- 仅 `TestColor_Fprint_ByteCount/enabled_multiple_attributes` 失败，其余子用例与包内既有测试均通过。
- 根因：测试期望字符串写为 `"\x1b[1;31mhi\x1b[0m"`（Bold 在前），但本库 `New(FgRed, Bold)` 按参数插入顺序生成序列 `"31;1"`，`Fprint` 实际写入 `"\x1b[31;1mhi\x1b[0m"`（FgRed 在前）。前缀均为 7 字节，故字节计数 `n==13` 不受影响，纯属测试期望字符串的字符顺序错误，非实现缺陷。
- 修复：将 `TestColor_Fprint_ByteCount` 中多属性子用例的 `wantOutput` 从 `"\x1b[1;31mhi\x1b[0m"` 更正为 `"\x1b[31;1mhi\x1b[0m"`，与库的实际（且正确的）插入顺序行为一致。断言强度不变（仍为精确字符串 + 精确字节数）。

## 结论

unit_test 首次执行 **失败**（退出码 1），根因为测试期望字符串顺序笔误，将在自愈中修正 `color_test.go` 后重新 review 与 UT。
