# 在 squash 和自定义标签下仍能解码

被 `,squash` 展平的嵌入容器中的带标签指针也应递归转换；按 DecoderConfig.TagName 而不是写死默认标签。

允许范围：`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go` 与 `README.md`；不得引入依赖或改变反向解码规则。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
