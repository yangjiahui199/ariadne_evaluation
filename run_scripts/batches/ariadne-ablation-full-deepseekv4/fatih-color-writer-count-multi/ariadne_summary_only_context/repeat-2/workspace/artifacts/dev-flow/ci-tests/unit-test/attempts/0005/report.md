# unit_test 报告（attempt 0005）

- 状态：passed
- 命令（首次）：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：0
- 输出（原始见 `test-output.txt`）：

```
ok  	github.com/fatih/color	0.004s
```

- 命令（构建后重跑）：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`
- 退出码：0
- 输出（原始见 `test-output-rerun.txt`）：

```
ok  	github.com/fatih/color	0.007s
```

## 覆盖率

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -cover ./...`
- 退出码：0；`coverage: 87.4% of statements`（原始见 `coverage-output.txt`）。任务未给定覆盖率阈值，此处报告真实覆盖率。

## 执行说明

按本轮任务要求，对重新 review 后的候选执行指定验收命令：首次 `go test` 通过 → `go build ./...` 通过（构建输出为空，退出码 0，见 compile/attempts/0001/build-output.txt）→ 再次 `go test` 通过。当前源码/测试快照经 `dev_sim snapshot` 复核未变：source_snapshot `ff977a5c...`、test_snapshot `31236048...`、review_snapshot `daf9e6f0...`；未引入任何改动。

## 覆盖说明（R7 / A13–A16）

- **两个入口**：`TestColor_Fprint_CountsEscapes` 与 `TestColor_Fprintf_CountsEscapes` 分别覆盖 `Color.Fprint`、`Color.Fprintf`。
- **颜色启用/关闭**：两用例均显式构造 `enabled.EnableColor()` 与 `disabled.DisableColor()` 两组子用例，不依赖测试进程 TTY/环境判定。
- **各阶段写入错误路径**：`TestColor_Fprint_Fprintf_StopOnFirstError` 覆盖 Fprint 与 Fprintf 各自前缀/正文/复位三个失败点（含 Fprintf 前缀立即失败与 2 字节后失败分支）；`TestColor_Print_Printf_StopOnFirstError` 覆盖 Print/Printf 两种写入方式。
- `-run 'TestColor_(Fprint|Fprintf|Print|Printf)_' -v` 全部 PASS（见 `new-tests-verbose.txt`）。

原始输出文件：`test-output.txt`（首次验收命令）、`test-output-rerun.txt`（构建后重跑）、`coverage-output.txt`、`new-tests-verbose.txt`。
