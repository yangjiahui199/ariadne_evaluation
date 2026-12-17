# unit_test 报告（attempt 0008 · 构建后复核）

- 命令：`go test -count=1 ./...`
- 工作目录：项目根目录
- 工具链：go1.24.4 linux/amd64
- 退出码：`0`
- 输出：`ok  	github.com/mitchellh/mapstructure	0.010s`

## 结论

`go build ./...` 之后的复核单元测试通过（退出码 0）。命令、退出码与原始输出已持久化至
`artifacts/dev-flow/ci-tests/unit-test/attempts/0008/go-test.log`。
