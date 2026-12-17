# unit_test 报告（attempt 0003）

- 状态：passed
- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：0
- 输出：

```
ok  	github.com/fatih/color	0.005s
```

- 覆盖率（附加证据，`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -cover ./...`，退出码 0）：

```
ok  	github.com/fatih/color	0.008s	coverage: 87.4% of statements
```

## 重验原因

implement 阶段本轮（T10）对 `color.go` 中 `Color.Fprint`/`Color.Fprintf` 公开 GoDoc 做了文档/说明更新，使 source_snapshot 由 `d1913d75...` 变为 `ff977a5c...`；test_snapshot 未变（`31236048...`）。按「源码或构建输入变化从 review 重验」与任务要求，本轮对 unit_test 重新执行上述验收命令，将结果绑定到新 source_snapshot。

## 覆盖说明（R7 / A13–A16）

- **两个入口**：`TestColor_Fprint_CountsEscapes` 与 `TestColor_Fprintf_CountsEscapes` 分别覆盖 `Color.Fprint`、`Color.Fprintf`。
- **颜色启用/关闭**：两用例均显式构造 `enabled.EnableColor()` 与 `disabled.DisableColor()` 两组子用例，断言启用时输出含 ANSI 前缀与复位、n 含 ANSI 字节；关闭时仅正文、n 为正文字节，不依赖测试进程 TTY/环境判定。
- **各阶段写入错误路径**：`TestColor_Fprint_Fprintf_StopOnFirstError` 覆盖 Fprint 与 Fprintf 各自的前缀/正文/复位三个失败点（含 Fprintf 前缀立即失败与 2 字节后失败分支），断言首个错误传播、遇错即停、累计 n 含出错片段字节。
- 逐条 `-v` 运行全部 PASS（见 `new-tests-verbose.txt`）。

原始输出文件：`test-output.txt`（本轮验收命令输出）、`coverage-output.txt`、`new-tests-verbose.txt`。
