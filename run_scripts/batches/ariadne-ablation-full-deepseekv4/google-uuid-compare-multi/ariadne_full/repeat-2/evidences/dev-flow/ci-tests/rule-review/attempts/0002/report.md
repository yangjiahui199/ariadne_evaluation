# rule_review 报告（attempt 0002）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（google-uuid-compare，含 AC-7..AC-11 完整 16 字节与边界验收）
- 实现记录：`artifacts/dev-flow/implementations/implementation.json`（updated，implemented_pending_ci）
- 基线 review 快照：`84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8`（`artifacts/dev-flow/worktree/baseline.json`）
- 当前 review 快照：`db54e7e4ac380af8fbab05fd1fc00649e55e7ac56b167a44c8412cb7ea0802f9`（`dev_sim snapshot . --manifest`）
- 当前 source 快照：`a0eae0120d18bd36f54a2696baa5770131e3b1e3310680f524f70274d103a2b5`
- 当前 test 快照：`4e322091e944511bba1c8b6d58eb0a98b8d5dbad5c996c5c4f628a3a29dd63dd`

## 1. 改动范围核对（AC-5 / CON-1）

`git diff` 与 review manifest（32 项）逐文件比对，唯一业务变更：

| 文件 | 变更 |
| --- | --- |
| `util.go` | modified（新增 `Compare` + `bytes` 导入） |
| `util_test.go` | added（新增 `TestCompare`） |
| `README.md` | modified（新增 Compare 章节） |

受保护文件在当前 manifest 中哈希与基线完全一致（未修改）：`uuid.go`（`type UUID [16]byte`、Parse/ParseBytes/MustParse/Validate、String/URN/encodeHex、Variant/Version）、`version1.go`/`version4.go`/`version6.go`/`version7.go`、`hash.go`、`dce.go`、`node.go`、`node_js.go`、`node_net.go`、`time.go`、`marshal.go`、`null.go`、`sql.go`、`doc.go`、`go.mod`（哈希 `73da47b6...` 未变，无第三方依赖）。

## 2. Compare 语义核对（AC-1 / AC-2 / AC-3 / AC-7..AC-11）

`util.go:17`：

```go
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

- 签名正确：包级导出函数 `Compare(a, b UUID) int`（AC-1）。
- `UUID` 为 `type UUID [16]byte`（uuid.go:20），`a[:]` / `b[:]` 为完整 16 字节切片，覆盖第 1..16 字节（AC-7）。
- `bytes.Compare` 逐字节按无符号字典序比较，返回恰好 `-1` / `0` / `+1`（AC-2）。
- 首个不同字节决定结果，其后字节不再影响（AC-8）。
- 末字节（第 16 字节）参与比较（AC-9）。
- 字节按无符号 0..255 值比较，`0x80 > 0x7f`（AC-10）。
- 基于 16 字节原始字典序，不解析 version 位（第 7 字节高 4 位）或 timestamp 字段，也不依赖文本形式（AC-3 / AC-11）。
- 仅新增 `bytes` 标准库导入，无第三方依赖（CON-4）。

## 3. 单元测试覆盖核对（AC-4 / AC-7..AC-11）

`util_test.go` 的 `TestCompare` 共 12 个子用例，覆盖：

- 相等（nil、非零）：`equal_nil_uuid`、`equal_non-zero_uuid`
- 首字节差异：`a_less_than_b_at_first_byte`、`a_greater_than_b_at_first_byte`
- 中间字节差异：`a_less_than_b_at_middle_byte`、`a_greater_than_b_at_middle_byte`
- 末字节（第 16 字节）差异：`a_less_than_b_at_last_byte`、`a_greater_than_b_at_last_byte`（AC-9）
- 无符号字节比较：`unsigned_byte_comparison`（0x80 vs 0x7f → 1）（AC-10）
- 首个不同字节决定结果：`first_differing_byte_decides_regardless_of_later_bytes`（AC-8）
- 原始字节序而非版本位：`raw_byte_order_not_version-based_ordering`（byte6 0x40 vs 0x10，byte0 决定）（AC-11）
- 原始字节序而非时间排序：`bytes_after_timestamp_region_decide_result`（时间戳区 0-7 相同，byte8 差异仍被反映）（AC-11）

每例还断言反对称性 `Compare(b, a) == -Compare(a, b)`。

## 4. 结论

**rule_review: passed**

- 改动范围仅限 `util.go`、`util_test.go`、`README.md`，无越界（AC-5 / CON-1）。
- 未修改 UUID 表示 / 生成 / 解析，未改依赖（CON-2 / CON-3 / CON-4）。
- `Compare` 的 0 / -1 / +1 完整 16 字节逐字节无符号字典序语义正确，测试覆盖完整 16 字节与边界（AC-7..AC-11）。
