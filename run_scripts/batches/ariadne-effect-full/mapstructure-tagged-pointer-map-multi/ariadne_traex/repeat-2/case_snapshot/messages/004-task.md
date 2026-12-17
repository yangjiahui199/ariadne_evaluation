# 保留叶值、nil 与反向解码

不得解引用并展开时间、标量指针和没有对应标签的叶结构；nil 指针不 panic；原有 map→struct 行为不变。

允许范围：`mapstructure.go` 的 struct→map 路径、`mapstructure_test.go` 与 `README.md`；不得引入依赖或改变反向解码规则。

完成本轮后，对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码和结果并结束本轮。只需要 review 和 UT；不执行模拟编译、部署、功能测试、AB 或 CD。无需人工确认。
