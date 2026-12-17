# rule_review 0007：CI 阶段规则复核（seq-9 完整 CI）

## 结论

passed。对当前候选重新核对实现、边界、回归测试与用户可见说明，相对基线 `f06caf33` 的源码变更仍仅 `util.go` 与新增 `util_test.go`，全部落在允许路径内；无禁止文件改动、无依赖变更、无新增功能，也未修改 UUID 表示/生成/解析。本轮 CI 阶段未对受评源码/测试/文档做任何改动。

## 1. 变更边界（相对基线 f06caf33）

`git status --porcelain` 显示源码变更仅两处：

- `util.go`（已跟踪，M）：新增 `bytes` 导入与导出函数 `Compare(a, b UUID) int`，并附公开 GoDoc。
- `util_test.go`（未跟踪，新增）：Compare 的单元测试与回归。

`git diff --name-only` 相对基线的已跟踪差异仅 `util.go`；`util_test.go` 为新文件。`artifacts/`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/` 为工作流/证据基础设施与产物，非源码。

## 2. 实现核对（对照 REQ-1/REQ-2）

- `util.go:70-72`：`func Compare(a, b UUID) int { return bytes.Compare(a[:], b[:]) }`。
- `UUID` 为 `type UUID [16]byte`（`uuid.go`），`a[:]`/`b[:]` 为完整 16 字节切片。
- `bytes.Compare`（标准库）逐字节按无符号值字典序比较：0 相等、-1 a<b、+1 a>b；首个不同字节即决定结果，末字节（index 15）参与比较；不读取版本位、不做时间戳排序、不比较文本形式。

## 3. 回归测试核对（对照 REQ-3/REQ-6..REQ-12）

`util_test.go` 覆盖：

- 相等（`TestCompare/equal`，0）；首个不同字节（`first_byte_less/greater`，-1/+1）；末字节参与（`last_byte_less/greater`，-1/+1）；无符号高位字节（`0x7f_vs_0x80` 等）；非版本位/时间排序（`raw_byte_order_not_version_bits`、`raw_byte_order_not_timestamp_order`）。
- 反对称（`TestCompareAntisymmetric`）、可传递（`TestCompareTransitive`）、不修改值且不改变 `String()`（`TestCompareDoesNotMutate`）、排序集成（`TestCompareSortingIntegration`）。

五类回归场景（相等、首个不同字节、尾部不同、反向比较、排序集成）齐备。`grep` 确认 `util_test.go` 无 `t.Skip`、无网络/数据库/外部进程调用；唯一 SKIP 为 `seq_test.go` 中上游既有的 `TestClockSeqRace`（受 `-regressions` 门控，属受保护文件、本轮未改动）。

## 4. 用户可见说明核对（对照 REQ-13 / ACC-20）

`util.go` 中 Compare 的公开 GoDoc 明确：完整 16 字节逐字节无符号字典序；结果 -1/0/+1 对应关系；不是时间顺序、不基于版本位；边界例子（首字节决定、末字节参与、版本位/时间戳边界示例）；兼容例子（`sort.Slice` 用法、纯比较器不改输入、不改变 `String()`）。与实现和测试一致。

## 5. 不变性核对（对照 CON-1..CON-3、CON-5、CON-6）

- 未修改 UUID 表示/生成/解析；`go.mod` 仅 `module github.com/google/uuid` 且无 `require`；`go.sum` 不存在；仅新增标准库 `bytes` 导入。
- 受保护文件（`uuid.go`/`version*.go`/`node*.go`/`marshal.go`/`sql.go`/`time.go`/`hash.go`/`dce.go`/`null.go`/既有 `*_test.go`/`go.mod`）均未改动（`git diff --name-only -- <protected>` 为空）。
- 本轮（CI 阶段）未新增功能、未改动受评源码/测试/文档、未动原始基线。

## 6. 快照核对（T8/T9 同范围）

按共享范围（scope.json）重新计算：

- source_snapshot（T8）= `6fa4a8a8dd40fb33f3e235787697915b8d37a791aa31343d4c7a96a42b4e6f99`（与 implementation.json 一致）。
- test_snapshot（T9）= `c04ada7b38bf97487b9469a6dbd0219fd9913f9d846eb9f24ca0eefeca00f9e2`（一致）。
- review_snapshot = `1d5775bfac33808ed9a4dc5b9da2283be41dff90e04805d3583da646c593ca1d`（一致）。
- baseline_snapshot = `84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8`（git HEAD f06caf33 受控基线，未改动）。

已排除编译产物、缓存、临时测试环境与报告（`artifacts/`、`.dev_sim_data/`、`coverage` 等）。
