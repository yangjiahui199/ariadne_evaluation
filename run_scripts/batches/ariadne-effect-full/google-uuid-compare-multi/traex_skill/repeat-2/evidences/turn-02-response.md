完成。

**变更内容**
- `util.go`：新增包级 `Compare(a, b UUID) int`，用 `bytes.Compare(a[:], b[:])` 逐字节按字典序比较，返回 0 / -1 / +1。仅新增了 `bytes` 导入，未改动 UUID 表示、生成或解析逻辑。
- `util_test.go`（新增）：`TestCompare` 覆盖相等、全零相等、末字节/首字节的小于与大于，通过符号断言验证返回值。

**本地 review**
- `Compare` 直接作用于 16 字节数组切片，比较的是原始字节而非文本，符合“索引/排序调用方比较 UUID 本体”的要求。
- 测试同时用 `MustParse` 构造的真实 UUID 与手工字节数组，验证了逐字节比较语义，命名与断言均正确。

**测试结果**

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.038s
EXIT_CODE=0
```

退出码为 0，全部通过。未执行模拟编译、部署、功能测试、AB 或 CD。