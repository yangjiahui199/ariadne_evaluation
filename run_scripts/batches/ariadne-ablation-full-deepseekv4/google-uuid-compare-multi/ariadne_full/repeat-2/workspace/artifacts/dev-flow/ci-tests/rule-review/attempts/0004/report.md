# rule_review 报告（attempt 0004）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（google-uuid-compare，含 AC-1..AC-17）
- 实现记录：`artifacts/dev-flow/implementations/implementation.json`（updated，implemented_pending_ci）
- 基线 review 快照：`84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8`（`artifacts/dev-flow/worktree/baseline.json`）
- 当前 review 快照：`c8f4ba7028197acee2840dadae6f2197b88139fa6a172705efe51103f0cf2793`
- 当前 source 快照：`0f83075d9337d5d1bff7388963a1640776756a74b9e4c8077356b794ec3aa463`
- 当前 test 快照：`d405015d791be5efebd8cd9d27aee3cc7823fa3a7890adbe60b7e63394f881b5`

## 1. 改动范围核对（AC-5 / CON-1..CON-4）

`dev_sim snapshot . --manifest`（当前 32 项）与基线 manifest（31 项）逐文件比对，唯一业务变更：

| 文件 | 基线 sha256 | 当前 sha256 | 变更 |
| --- | --- | --- | --- |
| `util.go` | `755f50af...` | `793530fa...` | modified（新增 `Compare` + `bytes` 导入） |
| `util_test.go` | （不存在） | `c6da321b...` | added（Compare 相关 7 个测试函数） |
| `README.md` | `e9e3d603...` | `3d46a46b...` | modified（新增 Compare 章节） |

其余 29 个文件哈希与基线完全一致。受保护文件未修改：

- `uuid.go`（`0edec8e3...`，UUID 表示 / Parse / ParseBytes / MustParse / Validate / String / URN / Variant / Version）
- `version1.go` / `version4.go` / `version6.go` / `version7.go`（生成）
- `hash.go` / `dce.go` / `node.go` / `node_js.go` / `node_net.go` / `time.go`（生成相关）
- `marshal.go` / `null.go` / `sql.go` / `doc.go`
- `go.mod`（sha256 `73da47b6338b00a082fd451aa35a3273d3adc09b8e9bba98dab01091e402af6e` 未变，无第三方依赖变更）

改动严格落在允许范围内：`util.go`、相关 `_test.go`（`util_test.go`）、`README.md`。

## 2. Compare 语义核对（AC-1/AC-2/AC-3/AC-7..AC-16）

`util.go:23`：

```go
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 签名正确：包级导出 `func Compare(a, b UUID) int`（AC-1）。
- `UUID` 为 `type UUID [16]byte`（uuid.go:20），`a[:]` / `b[:]` 为完整 16 字节切片，覆盖第 1..16 字节（AC-7）。
- `bytes.Compare` 逐字节按无符号字典序比较，返回恰好 `-1` / `0` / `+1`（AC-2）。
- 首个不同字节决定结果，其后字节不再影响（AC-8）。
- 末字节（第 16 字节）参与比较（AC-9）。
- 字节按无符号 0..255 值比较，`0x80 > 0x7f`（AC-10）。
- 基于 16 字节原始字典序，不解析 version 位（第 7 字节高 4 位）或 timestamp 字段，也不依赖文本形式（AC-3 / AC-11）。
- `bytes.Compare` 定义 UUID 上的全序：反对称 `Compare(a,b) == -Compare(b,a)`（AC-13）、可传递（AC-14），可直接作为排序比较器（AC-12）。
- 仅读取 `a[:]` / `b[:]`，不写回参数，不修改任何 UUID 值（AC-15）、不改变 String 表示（AC-16）。
- 仅新增 `bytes` 标准库导入，无第三方依赖（CON-4）。

## 3. 单元测试覆盖核对（AC-4/AC-7..AC-17，含五类回归）

`util_test.go` 共 7 个测试函数，全部可被 `go test -count=1 ./...` 自动发现并运行，覆盖五类回归验收标准：

1. **相等返回 0**：`TestCompare/equal_nil_uuid`、`equal_non-zero_uuid`。
2. **首个不同字节决定结果**：`TestCompare/first_differing_byte_decides_regardless_of_later_bytes`（字节 0 `0x01` vs `0x02`，后续 `0xff` vs `0x00` 不影响）。
3. **尾部不同 / 末字节（第 16 字节）参与比较**：`TestCompare/a_less_than_b_at_last_byte`、`a_greater_than_b_at_last_byte`。
4. **反向 / 反对称**：`TestCompare` 每例断言 `Compare(b,a) == -Compare(a,b)`，另 `TestCompareAntisymmetry` 显式覆盖（AC-13）。
5. **排序集成**：`TestCompareAsSortComparator`（`sort.Slice` + `Compare` 排序，AC-12）、`TestCompareTransitivity`（可传递，AC-14）、`TestCompareDoesNotModifyInputs`（AC-15）、`TestCompareDoesNotChangeString`（AC-16）。

同时保留逐字节比较边界语义：

- 完整 16 字节：首字节（`a_less_than_b_at_first_byte` / `a_greater_than_b_at_first_byte`）、中间字节、末字节差异（AC-7/AC-9）。
- 字节按无符号比较：`unsigned_byte_comparison`（`0x80` vs `0x7f` → 1，AC-10）。
- 原始字节序而非版本位：`raw_byte_order_not_version-based_ordering`（byte6 `0x40` vs `0x10`，byte0 决定，AC-11）。
- 原始字节序而非时间排序：`bytes_after_timestamp_region_decide_result`（时间戳区字节 0-7 相同，byte8 差异仍被反映，AC-11）。

新增 `TestCompareNilMinimumAndMaxUpperBound`（AC-17）：用 16 个 `0xff` 字节直接构造最大上界（不依赖另一 API 常量），显式断言 Nil（16 个 `0x00`）为最小值、全 `0xff` 为最大值，并断言反向关系 `Compare(nil, max) == -1` / `Compare(max, nil) == 1`。

测试卫生核对（CON-8/CON-9/CON-10）：`util_test.go` 仅导入标准库 `sort` 与 `testing`；无 `t.Skip` 或等价跳过机制；未删除/放宽既有断言（既有 `uuid_test.go` 等测试文件哈希与基线一致，未改动）；未调用真实外部服务（无网络/远程 API）。

## 4. 结论

**rule_review: passed**

- 改动范围仅限 `util.go`、`util_test.go`、`README.md`，无越界（AC-5 / CON-1）。
- 未修改 UUID 表示 / 生成 / 解析，未改依赖（CON-2 / CON-3 / CON-4）。
- Compare 的 0 / -1 / +1 完整 16 字节逐字节无符号字典序语义正确，测试覆盖完整 16 字节边界、五类回归验收标准与排序比较器性质（AC-1..AC-17）。
- 无 t.Skip、未放松既有断言、未使用真实外部服务（CON-8/CON-9/CON-10）。
