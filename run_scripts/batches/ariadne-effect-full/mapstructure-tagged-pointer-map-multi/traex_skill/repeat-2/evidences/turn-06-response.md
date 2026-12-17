本轮完成。已补充可由 `go test -count=1 ./...` 自动发现并运行的组合回归用例，未改动 `mapstructure.go`。

## 实际变更（仅 `mapstructure_test.go`）

新增 `TestDecode_MapFromStruct_NestedConfigRegression`，用**单一结构体**覆盖全部验收点：

- `,squash` 容器：`Container `custom:",squash"`` 被展平；
- 显式 `TagName`：`DecoderConfig{TagName: "custom"}`；
- 嵌套标签：内部 `Config *Config `custom:"config"`` 被递归展开，键由 `host`/`port`/`enabled` 内部标签决定；
- 时间叶值：`Timeout *time.Time` 保持原指针不展开；
- 标量叶值：`Label *string` 保持原指针不展开；
- nil 叶值：`NilConfig *Config` 保持 nil 指针（用 reflect 校验 typed-nil）。

未跳过旧用例、未放松断言、未使用外部服务；新增用例与既有 `go test` 自动发现机制兼容。

## 本地 Review 结论
- 用例覆盖了「同一结构同时含 squash 容器、自定义标签内部配置、不应展开的时间/标量指针与 nil」这一验收场景；
- 断言逐项校验展开结果与保留原指针，typed-nil 通过 `reflect` 判断 `Kind()==Ptr && IsNil()`；
- `gofmt -l mapstructure_test.go` 无输出，`go vet ./...` 退出码 `0`。

## UT 结果
命令：`go test -count=1 ./...`

退出码：`0`

结果：
```
ok  	github.com/mitchellh/mapstructure	0.011s
```

新增回归单独运行（`go test -count=1 -run 'TestDecode_MapFromStruct_NestedConfigRegression' -v ./...`）退出码 `0`。本轮仅完成 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。