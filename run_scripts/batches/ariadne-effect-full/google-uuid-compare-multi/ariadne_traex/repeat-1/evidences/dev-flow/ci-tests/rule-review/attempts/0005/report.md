# rule_review 0005：本地规则 review（文档变更轮）

## 结论

passed。本轮实际变更仅限 `util.go` 中 `Compare(a, b UUID) int` 的公开 GoDoc 说明，未新增其他功能；未修改 UUID 表示/生成/解析逻辑；`go.mod` 与依赖及不相关行为保持不变。GoDoc 已明确完整 16 字节逐字节无符号字典序、结果 -1/0/+1 的对应关系、非时间顺序且不基于 UUID 版本位排序，并含边界与兼容例子。

## 1. 本轮变更边界（文档变更）

本轮（seq-7「更新用户可见的说明」）仅扩充 `util.go` 中 `Compare` 的公开 GoDoc，对应实现记录 `implementation.json` 的 `TODO-5`（`change` 注明「本轮仅改文档，未新增其他功能」），`TODO-1`（Compare 函数）与 `TODO-2`（测试）均标注「本轮未改动」。

`git diff --name-only` 相对基线 `f06caf33` 的源码差异为 `util.go`（已跟踪，修改）与 `util_test.go`（新增，未跟踪）；其中本轮新增的增量仅为 `util.go` 的 GoDoc 文本，`util_test.go` 为先前轮次已就位的测试代码、本轮未改动。两者均落在允许路径内（`util.go`、`util_test.go`、`README.md`、`doc.go`）。

其余未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工作流/证据基础设施，非源码。`git diff -- go.mod go.sum` 为空，`go.sum` 不存在。

## 2. GoDoc 内容核对（对照 ACC-20 / REQ-13）

| 要求 | GoDoc 证据 | 状态 |
| --- | --- | --- |
| 完整 16 字节逐字节无符号字典序 | "comparing two UUIDs byte by byte, treating each byte as an unsigned value and ordering them lexicographically across the full 16-byte representation" | 满足 |
| 结果 -1/0/+1 对应关系 | "-1 if a < b / 0 if a == b / +1 if a > b" | 满足 |
| 非时间顺序 | "it is not chronological" | 满足 |
| 不基于 UUID 版本位排序 | "it does not consult the UUID version bits or any timestamp ordering derived from them" | 满足 |
| 边界例子 | "the last byte is still compared when all preceding bytes are equal"（首字节决定 + 末字节参与）；并给出「版本位较大者因早前字节更小而排前」及「RFC 4122 v1 低有效位时间戳位于前四字节、字节序可与数值时间序相反」的边界示例 | 满足 |
| 兼容例子 | "Compare can be used as an ordering function for sorting UUIDs… sort.Slice(uuids, func(i, j int) bool { return Compare(uuids[i], uuids[j]) < 0 })"；并说明纯比较器不改输入、不改变 String() 表示 | 满足 |

## 3. 不变性核对

- 未新增其他功能：本轮仅改文档，`Compare` 实现仍为 `bytes.Compare(a[:], b[:])`，无新增导出符号或逻辑分支。
- UUID 表示：`uuid.go` 的 `type UUID [16]byte` 未改动。
- 生成逻辑：`randomBits`、`version*.go` 等未改动。
- 解析逻辑：`xvalues`/`xtob` 未改动。
- 依赖：`go.mod` 仅 `module github.com/google/uuid`、无 `require`，`go.sum` 不存在；仅使用标准库 `bytes`，无新增外部依赖。
- 不相关行为：本轮为纯文档变更，不影响任何运行行为。

## 4. 快照核对

- `source_snapshot` = `6fa4a8a8dd40fb33f3e235787697915b8d37a791aa31343d4c7a96a42b4e6f99`，与 `implementation.json` 一致。
- `test_snapshot` = `c04ada7b38bf97487b9469a6dbd0219fd9913f9d846eb9f24ca0eefeca00f9e2`，与 `implementation.json` 一致。
- `review_snapshot` = `1d5775bfac33808ed9a4dc5b9da2283be41dff90e04805d3583da646c593ca1d`，与 `implementation.json` 一致。
- `baseline_snapshot` = `84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8`，沿用既有 git HEAD 受控基线。
