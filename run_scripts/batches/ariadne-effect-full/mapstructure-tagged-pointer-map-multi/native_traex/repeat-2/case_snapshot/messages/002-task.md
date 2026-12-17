# 转换嵌套的带标签结构体指针

从结构体解码到 map 时，把非 nil 且类型内有配置标签的结构体指针递归转成映射；内部标签决定键。

允许范围：`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go` 与 `README.md`；不得引入依赖或改变反向解码规则。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
