本轮要求的三类边界（时间/标量指针、无标签叶结构、nil、反向解码）在上一轮实现中已覆盖，本轮复核确认无需新增代码改动。

## 复核结论

- **叶值保留**：`structHasTags` 对无标签的 struct 类型返回 `false`，`time.Time` 与无标签匿名 struct 不会被解引用展开；标量指针因 `v.Elem().Kind()` 非 `Struct` 也不走展开分支。已验证 `*time.Time`、`*int`、`*struct{ Text string }` 均按原指针保留。
- **nil 不 panic**：解引用前有 `!v.IsNil()` 守卫，nil 指针落入原有 `default` 分支，按既有行为存储为类型化 nil 指针（未 panic）。
- **反向解码不变**：未触碰 `decodeStructFromMap` 等 map→struct 路径；已验证 `map[string]interface{}` → 含 `*Child` 指针的结构体仍正常解码。
- 未引入依赖。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/mitchellh/mapstructure	0.010s`

工作区仍仅 `mapstructure.go` 有改动（临时验证文件已删除）。