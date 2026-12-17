# rule_review 报告（attempt 0007 / TODO-CI-4 完整五阶段 CI）

- 阶段：rule_review
- 状态：passed
- 执行时间（UTC）：2026-12-05T13:19:01Z
- 本轮性质：review-only。候选已定稿（TODO-IMPL-4），未发现缺陷，未做任何代码或文档改动。

## 审查对象与依据

对本轮定稿候选上已累计完成的 `uuid.Compare(a, b UUID) int` 交付（实现 + 公开 GoDoc + 自动化回归测试）做本地规则 review。依据：

- `git status --porcelain`：仅 `M util.go`（modified）与 `?? util_test.go`（新增），其余为框架目录（`.ariadne/` `.claude/` `.codex/` `.trae/` `artifacts/`，均不在业务变更内）。
- `git diff`：`util.go` 相对基线新增 41 行（`Compare` 函数及其公开 GoDoc），其余业务源码文件无 diff。
- dev_sim 快照（review 范围 `.` 排除 `artifacts`/`.dev_sim_data`）：`review_snapshot = 1d109e1dee49c8dcdf0fb6ee2ba099f7e8c9e363ffeda2f726d4c6741bf9204c`（101 项）；`source_snapshot = a279e377f4d30315fde0375d8383c7e2947a82d59e79c38c0d32a6414f33aea5`；`test_snapshot = 1e7b02d038612cd4d1084610dc4a9c70651e643938cea25d41080bcb8f139d60`，与实现记录一致。
- 基线：`baseline_snapshot = acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（`worktree/baseline.json`，未改动）。

## 改动范围核对（AC-5 / AC-6 / CON-1..CON-3 / CON-11）

| 文件 | 变更 | 是否允许 | 说明 |
| --- | --- | --- | --- |
| `util.go` | modified | 是 | 仅新增包级导出函数 `Compare(a, b UUID) int` 及其公开 GoDoc；`randomBits`、`xtob`、`xvalues`、`import ("io")` 均未变动。 |
| `util_test.go` | added | 是 | 新增 `TestCompare`（11 子用例）、`TestCompareTransitive`、`TestCompareSortIntegration`。 |
| 其它 `*.go` / `go.mod` | 未改动 | — | `uuid.go`、`version*.go`、`node*.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`doc.go` 等均无 diff。 |

- `protected_paths_touched = []`：未触碰任何受保护路径。
- 未改动 UUID 表示（`type UUID [16]byte`）、生成（`New*`/`rander`/`randomBits`）或解析（`Parse`/`ParseBytes`/`xtob`/`Validate`）。
- 未新增外部依赖（`go.mod` 无 diff，`util.go` import 仍仅 `io`）。

## Compare 实现语义核对（REQ-1 / REQ-7 / CON-4）

实现（`util.go`）：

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

| 要求 | 核对 |
| --- | --- |
| 完整 16 字节逐字节比较 | `len(a)` 对 `[16]byte` 恒为 16，循环覆盖索引 0..15 ✅ |
| 字节按无符号比较 | `a[i]`/`b[i]` 为 `byte`（`uint8`），`<`/`>` 比较，0x80 > 0x7f ✅ |
| 首个不同字节决定结果 | 命中首个 `a[i] != b[i]` 即 `return`，后续字节不参与 ✅ |
| 末字节/第 16 字节（索引 15）参与 | 循环上界 `len(a)` 含索引 15 ✅ |
| 相等返回 0 / a<b 返回 -1 / a>b 返回 +1 | 三值约定正确 ✅ |
| 非文本/版本位/时间顺序 | 直接比较原始字节，不解析 `String()`、不 mask 版本/变体位、不按时间字段 ✅ |

## 回归测试覆盖核对（REQ-4 / AC-14..AC-20 / CON-6..CON-8）

| 场景 | 覆盖点 |
| --- | --- |
| 相等 | `TestCompare/equal` → 0 ✅ |
| 首个不同字节 | `first_byte_a_less`(-1)、`first_byte_a_greater_unsigned`(+1，0x80>0x7f)、`middle_byte_1_a_less`(-1)、`middle_byte_7_a_greater`(+1) ✅ |
| 尾部不同（含末字节） | `middle_byte_14_ignores_later_byte`、`last_byte_a_less`、`last_byte_a_greater`、`last_byte_unsigned_0x80_gt_0x7f` ✅ |
| 反向（反对称） | 每子用例 `Compare(b,a) == -Compare(a,b)` 与 `Compare(a,a)==0`/`Compare(b,b)==0` ✅ |
| 排序集成 | `TestCompareSortIntegration` 以 `bytes.Compare` 独立基准核对升序一致 ✅ |
| 完整 16 字节边界 | 首/中间/末字节（索引 15）、0x7f/0x80 无符号边界、版本/变体位按原始字节 ✅ |
| 反对称/传递/纯函数 | `TestCompareTransitive` 升序链传递性；每子用例校验输入 16 字节值与 `String()` 调用前后不变 ✅ |

用例均可被 `go test -count=1 ./...` 发现并运行，无 t.Skip/build tag 跳过、无放松旧断言、无依赖真实外部服务。

## 公开 GoDoc 一致性核对（REQ-5 / AC-21..AC-24 / CON-9）

`util.go` 的 `Compare` GoDoc 逐项一致：明确「原始 16 字节、逐字节无符号、首个不同字节决定结果、末字节（索引 15）参与、不解释版本/变体/时间戳、非时间/版本顺序」；明确结果 `0 / -1 / +1`；含 `0x80 > 0x7f` 与末字节、首个不同字节的边界例子；声明纯函数、相等 iff `a == b`、可作 `sort.Slice` 比较器并附升序示例。与实现及测试语义一致。✅

## 结论

本轮 rule_review 通过：改动范围仅限允许路径 `util.go`（实现 + GoDoc）与新建 `util_test.go`，未触碰受保护路径、未改动 UUID 表示/生成/解析、未新增依赖；`Compare` 语义、回归测试与公开 GoDoc 三者一致；无缺陷，本轮未做任何代码或文档改动。
