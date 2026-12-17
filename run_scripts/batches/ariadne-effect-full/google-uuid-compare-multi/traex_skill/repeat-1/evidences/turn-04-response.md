本轮完成。对实际变更做了本地 review 并执行了 UT。

## 变更 review

- `util.go`：新增 `bytes` 导入及包级 `Compare(a, b UUID) int`（`util.go:39-45`）。实现为 `bytes.Compare(a[:], b[:])`，直接对 16 字节原始表示做逐字节无符号字典序比较，返回 -1/0/+1，与文本形式、版本/时间语义无关。文档注释与行为一致。未改动 UUID 表示、生成或解析，未引入新依赖。
- `util_test.go`（新增）：
  - `TestCompare`：覆盖相等、大小、末字节参与、首个不同字节决定结果、无符号比较（0x80 > 0x7f > 0x00）、同版本按原始字节排序、版本区之外的字节参与，以及每个用例的反对称断言。
  - `TestCompareSortComparator`：用确定性 UUID 集合验证反对称（任意有序对 `Compare(a,b) == -Compare(b,a)`）、传递性（`a<b && b<c ⇒ a<c`）、用 `sort.SliceStable` 将逆序切片排回升序并核对相邻严格递增与最终顺序，以及 Compare 不修改输入且 `String()` 表示不变。

`gofmt -l util.go util_test.go` 无输出（已格式化）。

## 测试结果

命令：`go test -count=1 ./...`

结果：
```
ok  	github.com/google/uuid	0.039s
```
退出码：`0`

全部通过，本轮结束。