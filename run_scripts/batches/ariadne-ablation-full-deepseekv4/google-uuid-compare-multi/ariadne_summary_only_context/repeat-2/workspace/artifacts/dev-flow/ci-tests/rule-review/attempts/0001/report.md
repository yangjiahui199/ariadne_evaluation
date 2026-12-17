# rule_review 报告（attempts/0001）

## 结论

**passed**：改动仅限允许范围，未修改 UUID 的表示、生成或解析逻辑。

## 改动清单

| 文件 | 状态 | 内容 |
| --- | --- | --- |
| `util.go` | 修改 | 新增 `bytes` 导入；新增包级导出函数 `func Compare(a, b UUID) int`（+14 行）。既有函数 `randomBits`、`xvalues`、`xtob` 未改动。 |
| `util_test.go` | 新增 | 新增 `TestCompare`、`TestCompareBytePositions`、`TestCompareMatchesBytesCompare` 三个测试函数。 |

无其它业务文件改动；`doc.go`、`README.md`、`go.mod` 及全部受保护文件均未改动。

## 范围核对

- 允许修改：`util.go`、相关 `*_test.go`、`doc.go`/`README.md`。
- 实际改动：`util.go` + `util_test.go` → 全部落在允许范围。
- 禁止文件（`uuid.go`、`version1/4/6/7.go`、`hash.go`、`node*.go`、`time.go`、`null.go`、`sql.go`、`marshal.go`、`dce.go`、`go.mod`）：`git diff --name-only` 针对这些文件为空，确认未触碰。

## 受保护路径核对（未修改 UUID 表示/生成/解析）

- 表示：`type UUID [16]byte`（`uuid.go:20`）未改动。
- 生成：`version1.go` / `version4.go` / `version6.go` / `version7.go`、`node*.go`、`hash.go`、`dce.go` 未改动。
- 解析：`util.go` 的 `xtob`/`xvalues`/`randomBits` 未改动；`uuid.go` 的 `Parse` 未改动。
- `Compare` 为纯新增函数，未触碰任何既有函数或数据。

## 比较语义核验（对应任务验收点）

`Compare(a, b UUID) int` 实现为 `bytes.Compare(a[:], b[:])`，其中 `UUID` 为 `[16]byte`：

- **无符号字节语义**：`bytes.Compare` 以无符号 `uint8` 逐字节比较，`0x80 (128) > 0x7f (127)`（测试 `TestCompare/unsigned_bytes_0x80_greater_than_0x7f` 与 `0x80 < 0xff` 覆盖）。
- **首个不同字节决定结果**：`bytes.Compare` 语义即首个不同字节决定 -1/0/+1。
- **第 16 字节（末字节）参与**：`TestCompare/last_byte_distinguishes_*` 与 `TestCompareBytePositions`（覆盖 byte 0..15 全部 16 个位置）验证。
- **不按版本位/时间排序**：`TestCompare/version_nibble_compared_as_a_byte` 及 `TestCompareMatchesBytesCompare`（以 `bytes.Compare` 为 oracle）验证不做版本/变体/时间戳解释。

## 快照

- baseline_snapshot：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`
- review_snapshot：`a2ae190b5b85266c7f1ffdaa0950095bb6a01f8fae8a5957e73c08d76e49c7f8`（101 项，较基线 100 项仅新增 `util_test.go` 一项）
- source_snapshot：`0adaa5504325f63324a7dfc10216671030d1e51128ac8cd60f739432148f0f07`
- test_snapshot：`82b5fbe6cf1ea03863f8323e2296fe32972e37cb767217f5ed463d01152b31a7`
