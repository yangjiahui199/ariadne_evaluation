本轮完成。

## 变更内容

**`util.go`** — 新增包级比较函数：

```go
// Compare returns an integer comparing two UUIDs byte-by-byte in lexicographic
// order. It returns -1 if a sorts before b, 0 if a is equal to b, and +1 if a
// sorts after b. The comparison is performed on the raw 16-byte representation
// and does not depend on the UUID's text form or version semantics.
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 逐字节字典序，基于 `[16]byte` 原始表示，与文本格式和版本语义无关。
- 仅在 util.go 增加 `bytes` 导入，未改动 UUID 表示、生成或解析。

**`util_test.go`**（新增）— `TestCompare` 表驱动测试，覆盖相等（含自反）、小于、大于、仅在末字节不同的情况，并校验反对称性（`Compare(b,a) == -Compare(a,b)`）。

## 本地 review

- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- 审查确认 `bytes.Compare` 恰好返回 `-1 / 0 / +1`，满足契约；未触碰依赖与无关行为。

## 测试结果

- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：

```
ok  	github.com/google/uuid	0.042s
```

本轮结束，未执行模拟编译、部署、功能测试、AB 或 CD。