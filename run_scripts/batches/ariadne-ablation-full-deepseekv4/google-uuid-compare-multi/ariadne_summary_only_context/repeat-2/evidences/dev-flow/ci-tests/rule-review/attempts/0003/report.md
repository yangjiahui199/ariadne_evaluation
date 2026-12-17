# rule_review 报告（attempts/0003）

## 结论

**passed**：改动仅限允许范围（`util.go` + 新增 `util_test.go`），未修改 UUID 的表示、生成或解析逻辑；`Compare` 实现满足反对称性、传递性，为纯函数（不修改入参 16 字节值、不改变 String 表示），并覆盖相等、首个不同字节、尾部不同、反向、排序集成五种场景，无跳过旧用例、无放宽断言、不使用真实外部服务。

## 差异核对（真实 review 快照 vs 基线）

以 `dev_sim snapshot . --project-root . --exclude artifacts --manifest --json` 的当前 review 快照逐文件比对基线 `baseline.json`（100 项）：

- 新增（ADDED）：`util_test.go`（1 项，sha256 `80e6a5c9dd05df0c4e4e076ecd93f167f4f8d6c6a5d9d4d0caca38e6e8bfc391`）
- 修改（CHANGED）：`util.go`（1 项，基线 `755f50af...` → 当前 `98486cf914cac3da2a0cb0afb93df802ff7ba9e58c1c8182cc3cada210dd888f`）
- 删除（REMOVED）：无
- 未变化：99 项

当前 review_snapshot 共 101 项。除 `util.go` 与 `util_test.go` 外，其余 99 项（含全部受保护文件）与基线 sha256 完全一致。

## 改动清单

| 文件 | 状态 | 内容 |
| --- | --- | --- |
| `util.go` | 修改 | 新增 `bytes` 导入；新增包级导出函数 `func Compare(a, b UUID) int`（+14 行，含 GoDoc）。既有函数 `randomBits`、`xvalues`、`xtob` 未改动。 |
| `util_test.go` | 新增 | 新增 `TestCompare`、`TestCompareBytePositions`、`TestCompareMatchesBytesCompare`、`TestCompareAntisymmetry`、`TestCompareTransitivity`、`TestCompareDoesNotMutate`、`TestComparePreservesString`、`TestCompareSortSlice` 及辅助函数 `uuidWithByte`、`compareTestUUIDs`。 |

`git diff --name-only` 仅含 `util.go`（tracked）；`util_test.go` 为新增未跟踪文件。其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工作流基础设施与产物目录，非本次实现改动。

## 范围核对

- 允许修改：`util.go`、`doc.go`、`README.md`（`allowed_paths`）；`*_test.go`（`allowed_test_paths`）。
- 实际改动：`util.go` + `util_test.go` → 全部落在允许范围。
- 禁止文件（`uuid.go`、`version1/4/6/7.go`、`hash.go`、`node.go`、`node_js.go`、`node_net.go`、`time.go`、`null.go`、`sql.go`、`marshal.go`、`dce.go`、`go.mod`）：review 快照比对中全部 99 项未变化，确认未触碰。

## 受保护路径核对（未修改 UUID 表示/生成/解析）

- 表示：`type UUID [16]byte`（`uuid.go:20`）未改动。
- 生成：`version1.go` / `version4.go` / `version6.go` / `version7.go`、`node*.go`、`hash.go`、`dce.go` 未改动。
- 解析：`util.go` 的 `xtob`/`xvalues`/`randomBits` 未改动；`uuid.go` 的 `Parse`/`MustParse`/`FromBytes`/`Validate` 未改动。
- `Compare` 为纯新增函数，未触碰任何既有函数或数据。

## 五种场景与比较器性质核验

### 五种场景覆盖

| 场景 | 覆盖点 |
| --- | --- |
| 相等 | `TestCompare/nil_uuid_equals_itself`、`TestCompare/known_uuid_equals_itself`（want 0）；`TestCompareAntisymmetry` 中 `Compare(a,a)==0` |
| 首个不同字节 | `TestCompareBytePositions/byte_0`；`TestCompare/unsigned_bytes_0x80_*`（byte 0）；`TestCompare/version_nibble_compared_as_a_byte` |
| 尾部不同 | `TestCompare/last_byte_distinguishes_a_less_than_b` 与 `..._greater_than_b`（下标 15）；`TestCompareBytePositions/byte_15` |
| 反向（反对称） | `TestCompare` 每个用例同时断言 `Compare(b,a) == -want`；`TestCompareAntisymmetry` 全样本两两断言 `Compare(a,b) == -Compare(b,a)` |
| 排序集成 | `TestCompareSortSlice`：`sort.Slice` 以 `Compare` 为比较器排序，断言结果按字典序非降序，且为纯置换（值与 String 均不变） |

### 逐字节字典序

`Compare(a, b UUID) int` 实现为 `bytes.Compare(a[:], b[:])`，其中 `UUID` 为 `[16]byte`：

- **签名**：`func Compare(a, b UUID) int`，包级导出，定义于 `util.go`（满足 `acc-signature`）。
- **无符号字节字典序**：`bytes.Compare` 以无符号 `uint8` 逐字节比较，`0x80 (128) > 0x7f (127)`、`0x80 < 0xff`（`TestCompare` 覆盖）。
- **首个不同字节决定结果**：`bytes.Compare` 语义即首个不同字节决定 -1/0/+1。
- **全部 16 字节（含末字节）参与**：`TestCompareBytePositions` 覆盖 byte 0..15 全部 16 个位置。
- **不按版本/变体/时间戳排序**：`TestCompare/version_nibble_compared_as_a_byte` 及 `TestCompareMatchesBytesCompare`（以 `bytes.Compare` 为 oracle）验证不做字段语义解释。

### 排序比较器性质

- **反对称性**：`bytes.Compare(a,b) == -bytes.Compare(b,a)`，且 `Compare(a,a) == 0`（`TestCompareAntisymmetry` 覆盖）。
- **传递性**：`bytes.Compare` 在字节序列上构成全序（`TestCompareTransitivity` 覆盖 `a<b ∧ b<c ⇒ a<c` 与 `a==b ∧ b==c ⇒ a==c`）。
- **纯函数/不修改入参**：`UUID` 按值传递，`bytes.Compare` 只读切片；`TestCompareDoesNotMutate` 覆盖调用前后 16 字节底层值不变。
- **String 表示不变**：`Compare` 不写入任何数据；`TestComparePreservesString` 覆盖调用前后 `a.String()`/`b.String()` 不变。

## 约束核验

- **不跳过旧用例**：`util_test.go` 无 `t.Skip`；既有一切测试文件（`uuid_test.go` 等）与基线 sha256 一致、未被删除或改动。`seq_test.go` 中 `TestClockSeqRace` 的 SKIP 为既有且未改动（与基线一致，仅在没有 race 检测器时跳过），非本次引入。
- **不放宽断言**：断言均为精确值比较（`got != tt.want` / `Compare(a,b) != -Compare(b,a)` 等），无放宽或弱化。
- **不使用真实外部服务**：`util_test.go` 仅导入标准库 `bytes`/`fmt`/`sort`/`testing`，配合本地 `MustParse` 构造，无网络、无外部进程、无真实服务调用。

## 快照

- baseline_snapshot：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`
- review_snapshot：`7b2f76ff181e8d0c2b68d0ac688a10aec34de37378c30d8a495fb73a30a7c51e`（101 项，较基线 100 项仅新增 `util_test.go` 一项，且 `util.go` 内容变更）
- source_snapshot：`0adaa5504325f63324a7dfc10216671030d1e51128ac8cd60f739432148f0f07`
- test_snapshot：`cccc29451cb29b66609ee1aceb7c110ad80f7d9f99bc5acdb65493226cff2deb`
- snapshot_generated_at：`2026-12-05T12:56:32Z`
