完成本轮。变更与验证结果如下。

## 变更内容

**`util.go`** — 新增包级公开函数 `Compare`：

```go
// Compare returns an integer comparing two UUIDs lexicographically.
// The result will be 0 if a == b, -1 if a < b, and +1 if a > b.
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

（同时 `util.go` 的 import 增加了 `bytes`，实现逐字节按字典序比较，直接基于 `[16]byte` 的字节序，不涉及文本格式或版本语义。）

**`util_test.go`**（新增）— `TestCompare` 用一组按字节序升序排列的 UUID 做全量两两比较矩阵，验证 `-1 / 0 / +1` 三种结果，覆盖相等、小于、大于以及跨各字节位的边界。

## 本地 review

- `git diff` 仅涉及 `util.go`（+7 行）与新增 `util_test.go`，未改动 UUID 表示/生成/解析，未改动依赖或其他文件。
- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- `go vet ./...` 通过，退出码 0。

## 测试结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.037s
```

退出码：`0`。

仅执行了 review 与单元测试，未执行模拟编译、部署、功能测试、AB 或 CD。