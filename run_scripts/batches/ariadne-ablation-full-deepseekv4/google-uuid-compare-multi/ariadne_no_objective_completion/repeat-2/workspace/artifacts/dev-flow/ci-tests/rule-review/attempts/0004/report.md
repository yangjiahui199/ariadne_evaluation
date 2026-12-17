# rule_review 报告（attempt 0004）

- 结论：**passed**（无规则违规）

## 变更范围核对（对照 plan.json allowed_modify / forbidden_modify）

实际 git 差异（本轮重新核对）：

- 已修改跟踪文件：仅 `util.go`（`git diff --name-only` 输出 `util.go`，+14 行）。
- 新增未跟踪 Go 文件：仅 `util_test.go`（`git ls-files --others --exclude-standard -- '*.go'`）。
- `go.mod` 未出现在 diff 中（`git diff --name-only -- go.mod` 为空），依赖未变更。
- `gofmt -l util.go util_test.go` 输出为空（格式合规，退出码 0）。

| 检查项 | 结果 |
| --- | --- |
| 仅允许修改 util.go / 相关 _test.go / README / GoDoc | 通过（仅 util.go 修改、util_test.go 新增） |
| 不改 UUID 表示（UUID [16]byte、Version、Variant） | 通过（uuid.go 等未改动） |
| 不改生成逻辑（New/NewRandom/version1/4/6/7.go 等） | 通过（未改动） |
| 不改解析逻辑（Parse/MustParse/FromBytes/Validate 等） | 通过（未改动） |
| 不改 go.mod 与依赖 | 通过（go.mod 未变，仅新增标准库 bytes 导入） |
| 不改其他 .go 文件与不相关测试 | 通过（无其他改动） |
| 不跳过既有旧用例 | 通过（util_test.go 仅新增用例，无 t.Skip；既有 *_test.go 未改动） |
| 不放宽既有断言 | 通过（既有测试文件未改动，无断言放宽） |
| 不使用真实外部服务 | 通过（仅标准库 bytes/sort/testing 与内存/确定性数据，MustParse 为包内确定性解析） |

## 实现核对

`util.go`：

```go
// Compare returns an integer comparing two UUIDs lexicographically.
// ...
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 包级 `func Compare(a, b UUID) int`：符合 req-1。
- `UUID` 定义为 `[16]byte`，`a[:]` / `b[:]` 覆盖完整 16 字节；`bytes.Compare` 逐字节按无符号值（uint8，0..255）做字典序比较并返回 -1/0/+1：符号由首个不同字节决定、末字节（下标 15）参与比较、与版本位/时间排序无关。符合 req-2 与 acc-1..4、acc-9..12。
- `bytes.Compare` 不修改入参切片底层数组（纯读操作），不触碰 UUID 的 `String` 格式化路径：符合 req-6。
- 导出 GoDoc 注释以 `Compare` 开头：符合 req-4 / acc-8。

## 五类自动化回归场景覆盖核对（acc-17）

| 场景 | 覆盖位置 | 结论 |
| --- | --- | --- |
| 相等 | `TestCompare/equal_same`、`equal_reparsed`、`equal_nil`（`Compare(a,a)==0`） | 覆盖 |
| 首个不同字节 | `less_first_byte`、`greater_first_byte`、`sign_first_diff_ignores_later`、`less/greater_middle_byte`（符号由首个不同字节决定） | 覆盖 |
| 尾部不同 | `less_last_byte`、`greater_last_byte`（前 15 字节相同、仅末字节下标 15 不同） | 覆盖 |
| 反向 | `TestCompareAntisymmetric`：对 13 个 UUID 两两断言 `sign(Compare(a,b))==-sign(Compare(b,a))` 且 0 值对称 | 覆盖 |
| 排序集成 | `TestCompareAsSortComparator`：以 `Compare` 为 `sort.Slice` 的 less 排序并与 `bytes.Compare` 参考排序逐项一致 | 覆盖 |

此外还覆盖字节边界（无符号 0x00 vs 0xFF / 0x80 vs 0x7F、逐字节而非版本位/时间排序）、`TestCompareTransitive` 传递性、`TestCompareDoesNotModify` 不修改输入、`TestComparePreservesString` String 不变，以及 `TestCompareMatchesBytesCompare` 与 `bytes.Compare` 符号一致性。符合 req-3 / acc-7 / acc-9..18。

## 快照一致性

util.go / util_test.go / README.md / go.mod 的 sha256 与 implementation 的 source.json manifest 一致：

- util.go = `c6e30429180aa74d8a1c625ba02f9c537200e7820ca412b6becd701d68180d57`
- util_test.go = `6e6709ca6568ea4b5d28a2fad9563f06bc051d6ae40cd0e9698ffbf3af69f2e6`
- README.md = `e9e3d6031bda6a59d6e3a49fd29ded6291100803a19424a459acf2021cfd19dd`
- go.mod = `73da47b6338b00a082fd451aa35a3273d3adc09b8e9bba98dab01091e402af6e`

无代码漂移；当前 source/test/review 快照 ID 与 implementation.json 一致（source `14f240c7…`、test `943a1262…`、review `14a29cfd…`，生成时间 2026-12-05T10:39:33Z）。

## 结论

无规则违规；变更范围、实现语义、GoDoc 与五类自动化回归场景（相等、首个不同字节、尾部不同、反向、排序集成）均与当前任务及 plan.json 约束对应。rule_review = passed。
