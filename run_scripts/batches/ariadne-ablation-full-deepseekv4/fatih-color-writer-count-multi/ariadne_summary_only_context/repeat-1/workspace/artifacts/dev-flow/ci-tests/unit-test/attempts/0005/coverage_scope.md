# Coverage scope（attempt 0005）

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=coverage.out ./...`
- 退出码：0
- 覆盖范围：`./...`（模块 `github.com/fatih/color`，单包 `color`），仅业务源码与 `_test.go`，不含 coverage/build 输出与运行日志。
- 实测口径：statement（语句）覆盖率 84.4%。
- 阈值：任务/计划未规定覆盖率阈值，不自行设定；此处仅记录实测值。
- 说明：`writeColor`/`resetSeq`/`Fprint`/`Print`/`Fprintf`/`Printf`/`isNoColorSet`/`format` 等本次改动相关路径均 100% 覆盖；`SetWriter`/`UnsetWriter`/`unset` 等低阶方法为旧有直接调用路径，未被本次回归直接调用（其行为由 writeColor 等价覆盖成功路径字节流一致性验证）。
