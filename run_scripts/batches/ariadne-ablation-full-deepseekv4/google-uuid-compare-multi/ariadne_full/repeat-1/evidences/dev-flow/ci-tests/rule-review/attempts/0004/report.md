# rule_review 报告（TODO-CI-1 / attempt 0004）

- 阶段：rule_review
- 状态：passed
- 执行时间（UTC）：2026-12-05T11:31:55Z

## 审查对象

对当前工作区中 `util.go` 与 `util_test.go` 的实际变更执行本地规则 review，依据：

- `git status --porcelain` 与 `git diff`（实际工作区差异）
- 基线 review 清单 `artifacts/dev-flow/worktree/baseline.json`（100 项，基线快照 `acd85393…`，不重算）
- 当前 review 清单（101 项，当前快照 `7499dc3e…`，经 `dev_sim snapshot . --manifest --json` 重新计算）

## 变更清单（基线 → 当前）

| 文件 | 变更 | 内容 |
| --- | --- | --- |
| `util.go` | modified | 新增包级导出函数 `Compare(a, b UUID) int`（逐字节无符号字典序，0/-1/+1），含公开 GoDoc 注释；`randomBits`、`xtob`、`xvalues` 与 import 未改动。 |
| `util_test.go` | added | 新增 `TestCompare`（11 个子用例）、`TestCompareTransitive` 与 `TestCompareSortIntegration`，覆盖 0/-1/+1、完整 16 字节边界、反对称性、传递性、纯函数无副作用与排序集成。 |

相对上一轮 review（attempt 0003）仅 `util_test.go` 追加了 `TestCompareSortIntegration`（排序集成场景）；`util.go` 的 `Compare` 实现未再变动（`util.go` sha256 仍为 `5f22f06e…`，source_snapshot 仍为 `2ce6244c…`）。

基线 → 当前差异（`baseline_vs_current.json`）：`changed = [util.go]`、`added = [util_test.go]`、`removed = []`、`protected_paths_touched = []`。无文件删除，无其它业务文件变更。

## Compare 语义核对

`util.go` 中的实现为手写逐字节循环：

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

- `type UUID [16]byte`（uuid.go），因此 `len(a)` 恒为 16，循环覆盖字节索引 0..15 的完整 16 字节。✅
- 字节为无符号 `byte`（uint8），`a[i] < b[i]` / `a[i] > b[i]` 按无符号数值比较。✅
- 首个不同字节即返回，后续字节不影响结果；全部相等才返回 0。✅
- 相等返回 0、a<b 返回 -1、a>b 返回 +1，构成全序。✅
- 不使用文本/字符串比较，不依赖版本位或时间语义。✅

## 五种回归场景核对（REQ-4 / AC-14..AC-20，本次重点）

| 场景 | 覆盖位置 | 断言 |
| --- | --- | --- |
| ① 相等（返回 0） | `TestCompare/equal` | 全 0x00 vs 全 0x00 → 0 ✅ |
| ② 首个不同字节唯一决定 | `TestCompare/first_byte_a_less`、`first_byte_a_greater_unsigned`、`middle_byte_1_a_less`、`middle_byte_7_a_greater`、`middle_byte_14_ignores_later_byte` | 首个不同字节判定 -1/+1，更靠后字节不影响 ✅ |
| ③ 尾部不同（含末字节/第 16 字节） | `TestCompare/last_byte_a_less`、`last_byte_a_greater`、`last_byte_unsigned_0x80_gt_0x7f` | 前 15 字节相同、字节 15 不同判定 -1/+1 ✅ |
| ④ 反向 | 每个子用例内断言 `Compare(b, a) == -Compare(a, b)`；`TestCompareTransitive` 亦断言反向 | 符号相反 ✅ |
| ⑤ 排序集成 | `TestCompareSortIntegration` | 用 Compare 排序的结果与 `bytes.Compare` 独立计算的 16 字节无符号字典序升序一致，且排序结果自身在 Compare 下严格升序 ✅ |

以上均为 `Test` 前缀函数，可被 `go test -count=1 ./...` 实际发现并运行。

## 不跳过/不放松/不依赖外部服务核对（AC-20 / 约束 6/7/8）

1. 既有 `_test.go`（`json_test.go`、`null_test.go`、`seq_test.go`、`sql_test.go`、`uuid_test.go`）`git diff` 均为空，未被修改、未新增 `t.Skip`/`Skipf`/`SkipNow`/build tag；新增 `util_test.go` 亦无任何跳过逻辑。✅
2. 既有断言保持原语义与强度，未被放宽或删除。✅
3. `util_test.go` 仅 import `bytes`、`sort`、`testing`（标准库），无网络/数据库/真实外部服务调用。✅

## 规则核对

1. 允许目录/文件：变更仅落在 `util.go`（modified）与 `util_test.go`（added），均属计划允许路径（util.go、相关 _test.go）。✅
2. 禁止文件/保护路径：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node.go`、`node_js.go`、`node_net.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`doc.go`、`go.mod`、`README.md` 的 `git diff` 均为空。✅
3. UUID 表示/生成/解析：`type UUID [16]byte`、`New*`/`randomBits`/rand、`Parse`/`ParseBytes`/`xtob`/`Validate` 均未改动（`util.go` 仅新增 `Compare`，`randomBits`/`xtob` 逐行未变）。✅
4. 依赖与不相关行为：`go.mod` 无 `git diff`，`util.go` import 仍仅 `io`，未新增外部依赖；`Compare` 为纯新增导出函数，不影响既有行为。✅

## 结论

无允许目录/禁止文件/任务规则违规，五种回归场景（相等、首个不同字节、尾部不同含第 16 字节、反向、排序集成）齐全，且不跳过旧用例、不放松既有断言、不使用真实外部服务。rule_review 通过。
