本轮完成。对实际变更做了本地 review 并执行了 UT。

## 变更 review

- `util.go`（公开 GoDoc）：`Compare` 的注释更新为明确说明：
  - 对**整个 16 字节**表示逐字节按**无符号**字典序比较；
  - 结果 **-1 / 0 / +1**；
  - 基于原始字节而非规范文本形式，因此**不是时间顺序**，也不遵循版本语义；
  - 不修改任一 UUID。
- `util_test.go`：新增 `ExampleCompare`（`fmt` 导入），作为可运行、可被 `go test` 校验输出的兼容例子，演示 `-1` / `+1` / `0` 三种结果。

未改动 UUID 表示、生成或解析，未新增其他功能。`gofmt -l util.go util_test.go` 无输出（已格式化）。

## 测试结果

命令：`go test -count=1 ./...`

结果：
```
ok  	github.com/google/uuid	0.045s
```
退出码：`0`

（`ExampleCompare` 的 `// Output:` 由 `go test` 自动执行并校验通过。）

全部通过，本轮结束。