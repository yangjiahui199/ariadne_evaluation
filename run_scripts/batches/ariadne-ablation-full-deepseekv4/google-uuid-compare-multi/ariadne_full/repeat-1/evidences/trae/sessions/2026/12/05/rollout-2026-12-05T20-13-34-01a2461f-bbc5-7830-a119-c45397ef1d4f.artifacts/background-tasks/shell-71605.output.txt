# rule_review 报告（TODO-CI-1 / attempt 0005）

- 阶段：rule_review
- 状态：passed
- 执行时间（UTC）：2026-12-05T12:05:28Z

## 审查对象

对本次实际变更执行本地规则 review。本次变更仅为 `util.go` 中 `Compare(a, b UUID) int` 的公开 GoDoc 说明更新（REQ-5 / AC-21..AC-24），`util_test.go` 及其它文件相对上一轮 review（attempt 0004）均未改动。依据：

- `git status --porcelain` 与 `git diff -- util.go`（实际工作区差异）
- 基线 review 清单 `artifacts/dev-flow/worktree/baseline.json`（100 项，基线快照 `acd85393…`，不重算）
- 当前 review 清单（101 项，当前快照 `1d109e1d…`，经 `dev_sim snapshot . --project-root <root> --exclude artifacts --exclude .dev_sim_data --manifest --json` 重新计算）

## 变更清单（基线 → 当前，与上一轮一致）

| 文件 | 变更 | 内容 |
| --- | --- | --- |
| `util.go` | modified | 包级导出函数 `Compare(a, b UUID) int`（逐字节无符号字典序，0/-1/+1），本次仅扩充其公开 GoDoc 注释；函数体与 `randomBits`、`xtob`、`xvalues`、import 均未变动。 |
| `util_test.go` | added | `TestCompare`（11 个子用例）、`TestCompareTransitive`、`TestCompareSortIntegration`；本轮相对 attempt 0004 无任何改动。 |

## 本轮变更（相对 attempt 0004）

- `util.go` sha256：`5f22f06e…` → `16426793…`（仅 GoDoc 注释扩写）。
- `util_test.go` sha256：`1e9a93b1…`（不变，与本轮前一致）。
- 本轮未新增/删除/改动任何其它文件：`changed = [util.go]`、`added = []`、`removed = []`（相对上一轮）。

`Compare` 函数体与 attempt 0004 报告引用完全一致（逐行比对未变）：

```go
func Compare(a, b UUID) int {
	for i := 0; i < len(a); i++ {
		if a[i] < b[i] {
			return -1
		}
		if a[i] > b[i] {
			return 1
		}
	}
	return 0
}
```

因此本轮实际变更是文档（公开 GoDoc）说明更新，未新增功能、未改动 Compare 实现逻辑。

## 公开 GoDoc 覆盖核对（AC-21..AC-24 / CON-9）

当前 `util.go` 的 `Compare` GoDoc 逐项核对：

1. **整体 16 字节逐字节无符号字典序（AC-21）**：`The comparison is performed on the raw 16-byte representation. Bytes are compared one by one, from index 0 through index 15, each treated as an unsigned value, and the first differing byte determines the result.` ✅
2. **末字节（第 16 字节，索引 15）参与比较（AC-22）**：`The final byte (index 15) participates in the comparison like any other byte.` ✅
3. **返回 -1（a<b）/0（相等）/+1（a>b）（AC-21）**：`The result is 0 if a == b, -1 if a < b, and +1 if a > b.` ✅
4. **不是时间顺序（AC-21）**：`No interpretation of the version, variant, or timestamp fields is applied, and the canonical text form is not used: this is not a time or version ordering.` ✅
5. **边界例子（AC-22）**：
   - 无符号比较：`Because bytes are compared as unsigned values, 0x80 is greater than 0x7f.`
   - 首个不同字节决定结果（含首字节与中间字节）：`If the first difference occurs at any earlier index (including the first byte), that byte alone decides the order and the remaining bytes are ignored.`
   - 末字节例子：`if the first 15 bytes are equal and a[15] is 0x80 while b[15] is 0x7f, Compare reports a > b.` ✅
6. **兼容例子（AC-23）**：
   - 相等 iff 相等：`Compare(a, b) == 0 if and only if a == b, matching the built-in equality operator for [16]byte values.`
   - 全序可作排序比较器：`The ordering is a total order over UUID values, so Compare can be used directly as a sort comparator`，并附 `sort.Slice` 升序示例代码。
   - 不改变表示、兼容 map key / ==：`Compare is a pure function: it never modifies its arguments and does not change their String representation.` 与 `UUIDs remain usable as map keys and directly comparable with == as before.` ✅
7. **仅更新说明、不新增功能（AC-24）**：本轮 `util.go` 仅 GoDoc 注释扩写；`Compare` 函数体、`randomBits`、`xtob`、`xvalues`、import 与上一轮完全一致，未新增其它功能。 ✅

## 规则核对（AC-5 / AC-6 / AC-24 / CON-1..CON-9）

1. 允许目录/文件：本轮变更仅落在 `util.go`（modified，仅公开 GoDoc 说明），属计划允许路径（util.go / 公开 GoDoc）。✅
2. 禁止文件/保护路径：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node.go`、`node_js.go`、`node_net.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`doc.go`、`go.mod`、`README.md` 的 `git diff` 均为空；`git status --porcelain` 仅 `M util.go`（另 `?? util_test.go` 为上一轮新增、本轮未改）。✅
3. UUID 表示/生成/解析：`type UUID [16]byte`（uuid.go）、`New*`/`randomBits`/rand、`Parse`/`ParseBytes`/`xtob`/`Validate` 均未改动；`util.go` 中 `randomBits`/`xtob`/`xvalues` 逐行未变。✅
4. 依赖与不相关行为：`go.mod` 无 `git diff`，`util.go` import 仍仅 `io`，未新增外部依赖；本轮不改变既有行为。✅

## 结论

本轮实际变更仅为 `util.go` 中 `Compare` 公开 GoDoc 说明更新，覆盖新行为、边界与兼容例子，明确完整 16 字节逐字节无符号字典序、返回 -1（a<b）/0（相等）/+1（a>b）、且不是时间顺序；仅更新说明、未新增其他功能、未改动 UUID 的表示/生成/解析。无允许目录/禁止文件/任务规则违规。rule_review 通过。
