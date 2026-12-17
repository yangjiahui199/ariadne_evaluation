# unit_test 报告（attempt 0001）

- 状态：passed
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：0
- 输出：

```
ok  	github.com/fatih/color	0.004s
```

- 覆盖率（附加证据，`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -cover ./...`，退出码 0）：

```
ok  	github.com/fatih/color	0.006s	coverage: 87.0% of statements
```

- 新增用例（错误注入/字节计数）逐条以 `-v` 运行全部 PASS（见 `new-tests-verbose.txt`），包括：
  - `TestColor_Fprint_Fprintf_StopOnFirstError`（前缀立即失败 / 前缀 2 字节后失败 / 正文 1 字节后失败 / 复位 1 字节后失败 / Fprintf 正文 3 字节后失败 / Fprintf 复位 2 字节后失败）
  - `TestColor_Print_Printf_StopOnFirstError`（Print 前缀/正文/复位、Printf 正文/复位）
  - 字节计数用例 `TestColor_*_CountsEscapes`、`TestColor_*_CountsBytes*`

原始输出文件：`test-output.txt`（本轮验收命令输出）、`coverage-output.txt`、`new-tests-verbose.txt`。
