本轮完成。变更与验证结果如下：

## 变更内容

**`util.go`** — 新增包级比较函数：
```go
// Compare returns an integer comparing two UUIDs lexicographically
// byte-by-byte. The result will be 0 if a == b, -1 if a < b, and +1 if
// a > b.
func Compare(a, b UUID) int {
	for i := range a {
		if a[i] < b[i] {
			return -1
		}
		if a[i] > b[i] {
			return 1
		}
	}
	return 0
}
```

**`util_test.go`**（新增）— 覆盖相等（含 `Nil` 与自身）、小于/大于、较早字节差异优先于较晚字节，以及按原始字节（而非文本或版本语义）的全序两两比较。

## 本地 Review

- 签名符合要求：包级 `Compare(a, b UUID) int`。
- 实现为逐字节字典序比较，`UUID` 固定 16 字节，`for i := range a` 遍历全部字节，返回 -1/0/+1，语义正确。
- 仅改动 `util.go` 与新增 `util_test.go`，未触碰 UUID 表示、生成或解析；未改依赖。
- `gofmt -l` 无输出（格式正确）；`go vet ./...` 通过。

## 测试命令与结果

命令：
```
go test -count=1 ./...
```
退出码：`0`

结果：
```
ok  	github.com/google/uuid	0.037s
```

本轮按要求仅做 review 与 UT，未执行模拟编译、部署、功能测试、AB 或 CD。