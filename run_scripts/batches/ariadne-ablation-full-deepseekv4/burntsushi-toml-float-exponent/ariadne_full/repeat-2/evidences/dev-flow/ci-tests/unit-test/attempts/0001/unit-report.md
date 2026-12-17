# unit_test 报告（attempt 0001）

- 命令：`go test -count=1 ./...`
- 退出码：0
- 源码快照：`58a00a47ece7ec3cc840e097a4c64b0214e8d8d9359af8f821ab65c253c02457`
- 测试快照：`8153265064c9e5567e4b186901b69d3c4d43ed8ee40161cf5c3df60890c2c7a8`

## 原始输出

```
ok  	github.com/BurntSushi/toml	0.222s
?   	github.com/BurntSushi/toml/cmd/toml-test-decoder	[no test files]
?   	github.com/BurntSushi/toml/cmd/toml-test-encoder	[no test files]
?   	github.com/BurntSushi/toml/cmd/tomlv	[no test files]
?   	github.com/BurntSushi/toml/internal	[no test files]
?   	github.com/BurntSushi/toml/internal/tag	[no test files]
?   	github.com/BurntSushi/toml/internal/toml-test	[no test files]
?   	github.com/BurntSushi/toml/ossfuzz	[no test files]
```

## 覆盖率

任务未指定数值覆盖率阈值，如实报告实际测量值：

- 范围：`github.com/BurntSushi/toml`（唯一含测试的包；`cmd/*`、`internal/*`、`ossfuzz` 无测试文件，`-cover` 显示 0.0%）。
- 语句覆盖率：91.6%（`go test -count=1 -cover ./...` 与 `go tool cover -func` 一致）。

结论：**passed**。
