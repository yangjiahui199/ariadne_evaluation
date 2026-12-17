# unit_test 覆盖率口径（attempts/0004）

- 命令：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 -coverprofile=coverage.out ./...`
- 退出码：0
- 口径：statement（语句覆盖率），`go tool cover -func=coverage.out` 的 total 值。
- 实测：84.4%（`ok github.com/fatih/color 0.007s coverage: 84.4% of statements`）。
- scope：项目根目录 `./...`（模块 github.com/fatih/color，唯一包 color）。
- 任务未规定覆盖率阈值，不自行设定；本次按实测口径记录，作为当前源码 fd44acc8 的真实覆盖率证据。
- 对比说明：上游 0001 记录 91.0% 针对旧源码 c16a90d9（无错误传播语义），本轮源码新增 writeColor/resetSeq 与 TestColorWriter_ErrorPropagation 后实测为 84.4%。
