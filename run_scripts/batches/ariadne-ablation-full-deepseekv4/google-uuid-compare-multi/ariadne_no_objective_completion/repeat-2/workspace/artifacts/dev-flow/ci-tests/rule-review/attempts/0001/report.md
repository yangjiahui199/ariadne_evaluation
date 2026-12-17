# rule_review 报告（attempt 0001）

- 结论：**passed**（无规则违规）

## 变更范围核对（对照 plan.json allowed_modify / forbidden_modify）

实际 git 差异：

- 已修改跟踪文件：仅 `util.go`（`git diff --name-only` 输出 `util.go`）。
- 新增未跟踪 Go 文件：仅 `util_test.go`（`git ls-files --others --exclude-standard -- '*.go'`）。
- `go.mod` 未出现在 diff 中，依赖未变更。

| 检查项 | 结果 |
| --- | --- |
| 仅允许修改 util.go / 相关 _test.go / README / GoDoc | 通过（仅 util.go 修改、util_test.go 新增） |
| 不改 UUID 表示（UUID [16]byte、Version、Variant） | 通过（uuid.go 等未改动） |
| 不改生成逻辑（New/NewRandom/version1/4/6/7.go 等） | 通过（未改动） |
| 不改解析逻辑（Parse/MustParse/FromBytes/Validate 等） | 通过（未改动） |
| 不改 go.mod 与依赖 | 通过（go.mod 未变，仅新增标准库 bytes 导入） |
| 不改其他 .go 文件与不相关测试 | 通过（无其他改动） |

## 实现与任务规则核对

`util.go` 新增：

```go
// Compare returns an integer comparing two UUIDs lexicographically.
// The comparison is performed byte by byte over the 16 raw bytes of each
// UUID, without regard to their textual representation or version semantics.
// The result will be 0 if a == b, -1 if a < b, and +1 if a > b.
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 包级 `func Compare(a, b UUID) int`：符合 req-1。
- `bytes.Compare(a[:], b[:])` 对 16 字节逐字节字典序比较，返回 -1/0/+1：符合 req-2 与 acc-1/2/3/4（bytes.Compare 语义即为 0/-1/+1）。
- 导出 GoDoc 注释以 `Compare` 开头，说明逐字节比较、不含文本/版本语义、0/-1/+1 返回值：符合 req-4 / acc-8。
- `gofmt -l util.go util_test.go` 输出为空：格式合规。

## 测试覆盖核对

`util_test.go` 包含：

- `TestCompare`：覆盖 equal_same / equal_reparsed / equal_nil（相等）、less_first_byte / less_last_byte（小于）、greater_first_byte / greater_last_byte（大于），以及 NIL、首字节、末字节边界。
- `TestCompareMatchesBytesCompare`：对 7 个 UUID 两两组合核对与 `bytes.Compare(a[:], b[:])` 完全一致（符号一致）。

覆盖相等/小于/大于三种语义与边界场景：符合 req-3 / acc-7。

## 结论

无规则违规；变更范围、实现语义、GoDoc 与测试均与当前任务及 plan.json 约束对应。rule_review = passed。
