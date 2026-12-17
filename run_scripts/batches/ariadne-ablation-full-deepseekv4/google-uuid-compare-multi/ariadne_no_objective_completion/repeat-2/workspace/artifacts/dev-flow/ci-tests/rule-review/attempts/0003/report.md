# rule_review 报告（attempt 0003）

- 结论：**passed**（无规则违规）

## 变更范围核对（对照 plan.json allowed_modify / forbidden_modify）

实际 git 差异（本轮重新核对）：

- 已修改跟踪文件：仅 `util.go`（`git diff --name-only` 输出 `util.go`，+14 行）。
- 新增未跟踪 Go 文件：仅 `util_test.go`（`git ls-files --others --exclude-standard -- '*.go'`）。
- `go.mod`、`README.md` 未出现在 diff 中，依赖未变更。
- `gofmt -l util.go util_test.go` 输出为空（格式合规，退出码 0）。

| 检查项 | 结果 |
| --- | --- |
| 仅允许修改 util.go / 相关 _test.go / README / GoDoc | 通过（仅 util.go 修改、util_test.go 新增） |
| 不改 UUID 表示（UUID [16]byte、Version、Variant） | 通过（uuid.go 等未改动） |
| 不改生成逻辑（New/NewRandom/version1/4/6/7.go 等） | 通过（未改动） |
| 不改解析逻辑（Parse/MustParse/FromBytes/Validate 等） | 通过（未改动） |
| 不改 go.mod 与依赖 | 通过（go.mod 未变，仅新增标准库 bytes 导入） |
| 不改其他 .go 文件与不相关测试 | 通过（无其他改动） |

## 实现核对

`util.go`：

```go
// Compare returns an integer comparing two UUIDs lexicographically.
// The comparison is performed byte by byte over the 16 raw bytes of each
// UUID, without regard to their textual representation or version semantics.
// The result will be 0 if a == b, -1 if a < b, and +1 if a > b.
//
// Compare defines a total order over UUIDs: it is antisymmetric and
// transitive, so it may be used as the less function of sort.Interface or
// sort.Slice. It does not modify its arguments and does not change their
// String representation.
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 包级 `func Compare(a, b UUID) int`：符合 req-1。
- `UUID` 定义为 `[16]byte`（uuid.go:20），`a[:]` / `b[:]` 覆盖完整 16 字节；`bytes.Compare` 逐字节按无符号值（uint8，0..255）做字典序比较并返回 -1/0/+1：符号由首个不同字节决定、末字节（下标 15）参与比较、与版本位/时间排序无关。符合 req-2 与 acc-1..4、acc-9..12。
- `bytes.Compare` 不修改入参切片底层数组（纯读操作），不触碰 UUID 的 `String` 格式化路径：符合 req-6 的“不修改 UUID 值、不改 String 表示”语义。
- 导出 GoDoc 注释以 `Compare` 开头，显式声明逐字节比较、0/-1/+1 返回值、全序/反对称/传递、可作 sort.Interface/sort.Slice 比较器、不修改入参、不改 String 表示：符合 req-4 / acc-8。

## 测试覆盖核对（util_test.go）

- `TestCompare` 表驱动用例显式覆盖：
  - 首个不同字节决定符号、后续字节不影响：`sign_first_diff_ignores_later`（`UUID{0x02,0x00}` vs `UUID{0x01,0xff}` → +1）。
  - 末字节（第 16 字节，下标 15）参与比较：`less_last_byte` / `greater_last_byte`（仅末字节 0x78 vs 0x79 不同）。
  - 字节按无符号比较：`unsigned_00_lt_ff`（0x00 < 0xff）、`unsigned_80_gt_7f`（0x80 > 0x7f，最高位不作符号位）。
  - 逐字节字典序而非版本位/时间排序：`bytewise_not_version`（首字节 0x00 < 0x01 决定符号，尽管前者的版本位更高）。
  - 相等（equal_same / equal_reparsed / equal_nil）与首字节、中间字节大小关系用例。
- `TestCompareMatchesBytesCompare`：对 9 个 UUID 两两组合核对与 `bytes.Compare(a[:], b[:])` 符号完全一致。
- `TestCompareAntisymmetric`：对 13 个 UUID 两两核对 `sign(Compare(a,b)) == -sign(Compare(b,a))` 与零值对称性（acc-13）。
- `TestCompareTransitive`：对 13 个 UUID 三重循环核对 `Compare(a,b)<=0 && Compare(b,c)<=0 ⇒ Compare(a,c)<=0`（acc-14）。
- `TestCompareDoesNotModify`：比较前后对两个操作数做快照比对，确认 16 字节不变（acc-15）。
- `TestComparePreservesString`：比较前后核对 `a.String()` / `b.String()` 不变（acc-16）。
- `TestCompareAsSortComparator`：以 `Compare` 作为 `sort.Slice` less 函数排序，并核对结果与 `bytes.Compare` 参考排序逐项一致。

符合 req-3 / acc-7 / acc-9..16。

## 快照一致性

util.go / util_test.go / README.md 的 sha256 与 implementation 的 source.json manifest 一致：

- util.go = `c6e30429180aa74d8a1c625ba02f9c537200e7820ca412b6becd701d68180d57`
- util_test.go = `6e6709ca6568ea4b5d28a2fad9563f06bc051d6ae40cd0e9698ffbf3af69f2e6`
- README.md = `e9e3d6031bda6a59d6e3a49fd29ded6291100803a19424a459acf2021cfd19dd`

无代码漂移；当前 source/test/review 快照 ID 与 implementation.json 一致（source `14f240c7…`、test `943a1262…`、review `14a29cfd…`，生成时间 2026-12-05T10:39:33Z）。

## 结论

无规则违规；变更范围、实现语义、GoDoc 与测试均与当前任务及 plan.json 约束对应。rule_review = passed。
