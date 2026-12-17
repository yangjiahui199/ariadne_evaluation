# rule_review 报告（attempt 0005）

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（google-uuid-compare，含 AC-1..AC-18、CON-1..CON-11、out_of_scope_stages）
- 实现记录：`artifacts/dev-flow/implementations/implementation.json`（updated，implemented_pending_ci）
- 基线 review 快照：`84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8`（`artifacts/dev-flow/worktree/baseline.json`）
- 当前 review 快照：`00a80908c8c140743154c3b576bdcac431b751ec8401676f93e60926a04606ed`
- 当前 source 快照：`67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d`
- 当前 test 快照：`d405015d791be5efebd8cd9d27aee3cc7823fa3a7890adbe60b7e63394f881b5`

三者与 `implementation.json` 中记录的 source_snapshot / review_snapshot / test_snapshot 完全一致，说明本 review 针对的是当前最终有效代码（含本轮文档说明变更）。

## 1. 本轮实际变更（文档说明，REQ-3 / AC-18 / CON-11）

相较上一轮 ci_test（attempt 0004）的唯一业务变更落在 `util.go` 的公开 GoDoc：

- `util.go` sha256 由 `793530fa…`（仅 Compare 函数体 + bytes 导入）变为 `6de9b836…`（新增完整的公开 GoDoc 说明）。
- `README.md`（`3d46a46b…`）与 `util_test.go`（`c6da321b…`）与 attempt 0004 时一致，本轮未再改动。

`util.go:12-39` 的当前内容：

```go
// Compare returns an integer comparing two UUIDs by unsigned lexicographic
// order over their entire 16-byte representation. It returns 0 if a == b,
// -1 if a < b, and +1 if a > b.
// ...（首个不同字节决定结果、末字节/第 16 字节参与、字节按无符号比较 0x80>0x7f、
//     基于原始字节序而非版本位/时间排序、可作 sort.Slice 排序比较器、反对称、可传递、
//     不修改参数、不改变 String 表示）
// Example:
//   zero := MustParse("00000000-0000-0000-0000-000000000000")
//   max  := MustParse("ffffffff-ffff-ffff-ffff-ffffffffffff")
//   Compare(zero, max)  // -1
//   Compare(zero, zero) // 0
//   Compare(max, zero)  // +1
func Compare(a, b UUID) int {
	return bytes.Compare(a[:], b[:])
}
```

`README.md` 的 Compare 章节：

```markdown
###### Compare
`Compare(a, b UUID) int` compares two UUIDs byte by byte in lexicographic
order and returns `0` if they are equal, `-1` if `a` is less than `b`, and
`+1` if `a` is greater than `b`.
```

## 2. 文档语义核对（AC-18 / REQ-3）

- **整个 16 字节的无符号字典序**：GoDoc 明确写 `unsigned lexicographic order over their entire 16-byte representation`，并写明末字节（第 16 字节）参与比较、字节按无符号 8 位值比较（`0x80 > 0x7f`）。✓
- **返回 -1/0/+1**：GoDoc 与 README 均明确 `0 if a == b, -1 if a < b, +1 if a > b`。✓
- **不是时间顺序**：GoDoc 明确 `It is not a time order`，且 `does not use the UUID's version bits, variant bits, timestamp fields, or textual form`。✓
- **边界说明**：首个不同字节决定结果、末字节参与比较、字节按无符号比较均已写明。✓
- **兼容例子**：GoDoc 含 `sort.Slice` 排序比较器用法说明与 `zero/max` 三值例子；README 亦有词法序说明。二者至少其一满足「含兼容例子」要求。✓

结论：文档明确写出「整个 16 字节无符号字典序、-1/0/+1、非时间顺序」并含兼容例子，满足 AC-18。

## 3. 改动范围与「仅说明、无新功能」核对（AC-5 / CON-1..CON-4 / CON-11）

`dev_sim snapshot . --manifest`（当前 32 项）与基线 manifest（31 项）逐文件比对：

| 文件 | 基线 sha256 | 当前 sha256 | 变更 |
| --- | --- | --- | --- |
| `util.go` | `755f50af…` | `6de9b836…` | modified（Compare 函数 + bytes 导入 + 公开 GoDoc） |
| `util_test.go` | （不存在） | `c6da321b…` | added（Compare 相关 7 个测试函数） |
| `README.md` | `e9e3d603…` | `3d46a46b…` | modified（Compare 章节说明） |

其余 29 个文件哈希与基线完全一致，受保护文件未修改：

- `uuid.go`（`0edec8e3…`，UUID 表示 / Parse / ParseBytes / MustParse / Validate / String / URN / Variant / Version）未改。
- `version1.go` / `version4.go` / `version6.go` / `version7.go`（生成）未改。
- `hash.go` / `dce.go` / `node.go` / `node_js.go` / `node_net.go` / `time.go`（生成相关）未改。
- `marshal.go` / `null.go` / `sql.go` / `doc.go` 未改。
- `go.mod`（`73da47b6338b00a082fd451aa35a3273d3adc09b8e9bba98dab01091e402af6e`）未改，无第三方依赖变更。

**仅说明、无新功能**：本轮的文档改动只新增 `util.go` 的注释块与 `README.md` 的说明章节；`Compare` 函数体仍为 `return bytes.Compare(a[:], b[:])`（与上一轮一致，未改动），未新增任何其他函数、常量、类型或行为。`bytes` 为标准库导入，非第三方依赖。改动严格落在允许范围 `util.go`、相关 `_test.go`（`util_test.go`）、`README.md`，未触及表示 / 生成 / 解析逻辑，未改依赖与不相关行为。

## 4. Compare 语义与测试卫生复核（AC-1..AC-17 / CON-8..CON-10）

- `func Compare(a, b UUID) int { return bytes.Compare(a[:], b[:]) }`（util.go:37-39）：`UUID` 为 `type UUID [16]byte`（uuid.go:20），`a[:]`/`b[:]` 为完整 16 字节切片；`bytes.Compare` 逐字节按无符号字典序比较，返回恰好 -1/0/+1，首个不同字节决定结果，末字节参与比较，基于原始字节序而非版本位或时间排序，天然满足全序（反对称、可传递）、不写回参数（无副作用）。AC-1/2/3/7..16 全部满足。
- `util_test.go` 仅导入标准库 `sort` 与 `testing`；**无 `t.Skip`**；未删除/放宽既有断言（既有 `uuid_test.go`、`seq_test.go` 等测试文件哈希与基线一致）；未调用真实外部服务（无网络/远程 API）。
  - 说明：`go test -v` 输出中出现的 `--- SKIP: TestClockSeqRace` 来自既有的 `seq_test.go:20-23`（基线自带、哈希未变的 `-regressions` 开关跳过），并非本轮新增回归，也未改动该文件；本轮新增 `util_test.go` 无任何 skip。

## 5. 结论

**rule_review: passed**

- 本轮文档改动仅限 `util.go` 公开 GoDoc 与 `README.md` 说明内容，未新增其他功能、未改函数体（CON-11）。
- 文档明确写出「整个 16 字节无符号字典序、返回 -1/0/+1、非时间顺序」并含兼容例子（AC-18 / REQ-3）。
- 整体 diff 仅涉及 `util.go`、`util_test.go`、`README.md`，未修改 UUID 表示 / 生成 / 解析与依赖及不相关行为（AC-5 / CON-1..CON-4）。
- 无 t.Skip、未放松既有断言、未使用真实外部服务（CON-8/9/10）。
