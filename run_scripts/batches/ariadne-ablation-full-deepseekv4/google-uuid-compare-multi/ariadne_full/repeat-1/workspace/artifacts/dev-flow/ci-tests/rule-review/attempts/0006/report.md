# rule_review 报告（attempt 0006 / 复核累计交付）

- 阶段：rule_review
- 状态：passed
- 执行时间（UTC）：2026-12-05T12:38:23Z
- 本轮性质：review-only。未发现缺陷，未做任何代码或文档改动。

## 审查对象与依据

对当前候选上已累计完成的 `uuid.Compare(a, b UUID) int` 交付（实现 + GoDoc + 回归测试）做本地规则 review。依据：

- `git status --porcelain`：仅 `M util.go`（modified），`?? util_test.go`（untracked 新增），其余为框架目录（`.ariadne/` `.claude/` `.codex/` `.trae/` `artifacts/`）。
- `git diff`：`util.go` 相对基线新增 41 行（`Compare` 函数及其公开 GoDoc 注释），其余业务源码文件无 diff。
- 本地 sha256 清单（`review.raw.json`，101 项）：`util.go = 16426793531b2cb9d8bbe8ea1b3baae20801585657f5e4a43a3f8f1a3f2d6f25`，`util_test.go = 1e9a93b11b45ca73f6cd0e4bbfc53a68dfb7452638b29d01be93429f6802fa3e`，与 attempt 0005 记录一致（工作区业务源码逐字节未变）。

## 改动范围核对（AC-5 / AC-6 / CON-1..CON-9）

| 文件 | 变更 | 是否允许 | 说明 |
| --- | --- | --- | --- |
| `util.go` | modified | 是 | 仅新增包级导出函数 `Compare(a, b UUID) int` 及其公开 GoDoc；`randomBits`、`xtob`、`xvalues`、`import ("io")` 均未变动。 |
| `util_test.go` | added | 是 | 新增 `TestCompare`（11 子用例）、`TestCompareTransitive`、`TestCompareSortIntegration`。 |
| `README.md` | 未改动 | — | `git diff` 为空；公开说明由 `util.go` 上的 GoDoc 承担，语义一致。 |
| 其它 `*.go` / `go.mod` | 未改动 | — | `uuid.go`、`version*.go`、`node*.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`doc.go` 等 `git diff` 均为空。 |

- 未改动 UUID 的表示（`type UUID [16]byte` 不变）、生成（`New*`/`rander`/`randomBits` 不变）或解析（`Parse`/`ParseBytes`/`xtob`/`Validate` 不变）。
- 未新增外部依赖（`go.mod` 无 diff，`util.go` import 仍仅 `io`）。

## Compare 实现语义核对（REQ-5 / AC-21 / AC-22 / CON-9）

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
| 完整 16 字节逐字节比较 | `len(a)` 对 `[16]byte` 恒为 16，循环覆盖索引 0..15（全部 16 字节）✅ |
| 字节按无符号比较 | `a[i]`/`b[i]` 为 `byte`（`uint8`），用 `<`/`>` 比较，0x80 > 0x7f ✅ |
| 首个不同字节决定结果 | 命中首个 `a[i] != b[i]` 即 `return`，后续字节不再参与 ✅ |
| 末字节/第 16 字节（索引 15）参与 | 循环上界为 `len(a)`（含索引 15）✅ |
| 相等返回 0 | 16 字节全相等才走到 `return 0` ✅ |
| a<b 返回 -1、a>b 返回 +1 | 与 `bytes.Compare` 一致的三值约定 ✅ |
| 非文本/版本位/时间顺序 | 直接比较原始字节数组，不解析 `String()`、不 mask 版本/变体位、不按时间字段 ✅ |

## 回归测试覆盖核对（REQ-5 / AC-22 / CON-7..CON-9）

| 场景 | 覆盖点 |
| --- | --- |
| 相等 | `TestCompare/equal` → 0 ✅ |
| 首个不同字节 | `first_byte_a_less`(-1)、`first_byte_a_greater_unsigned`(+1，0x80>0x7f)、`middle_byte_1_a_less`(-1)、`middle_byte_7_a_greater`(+1) ✅ |
| 尾部不同（含末字节） | `middle_byte_14_ignores_later_byte`、`last_byte_a_less`、`last_byte_a_greater`、`last_byte_unsigned_0x80_gt_0x7f` ✅ |
| 反向（反对称） | 每个子用例内 `Compare(b,a) == -Compare(a,b)` 与 `Compare(a,a)==0`/`Compare(b,b)==0` ✅ |
| 排序集成 | `TestCompareSortIntegration`：以 `bytes.Compare` 独立基准核对升序结果一致 ✅ |
| 完整 16 字节边界 | 首字节、中间字节、末字节（索引 15）、0x7f/0x80 无符号边界、版本/变体位按原始字节（`version_nibble_raw_order`、`variant_bits_raw_order`）✅ |
| 反对称/传递/纯函数 | `TestCompareTransitive` 升序链传递性；每个子用例校验输入 16 字节值与其 `String()` 形式调用前后不变（无副作用）✅ |

上述用例均可被 `go test -count=1 ./...` 发现并运行，无跳过旧用例、无放松断言、无依赖真实外部服务。

## 公开 GoDoc 一致性核对（AC-21..AC-24）

`util.go` 的 `Compare` GoDoc 逐项一致：明确「原始 16 字节、逐字节无符号、首个不同字节决定结果、末字节（索引 15）参与、不解释版本/变体/时间戳、非时间/版本顺序」；明确结果 `0 / -1 / +1`；含 `0x80 > 0x7f` 与末字节、首个不同字节的边界例子；声明纯函数、相等 iff `a == b`、可作 `sort.Slice` 比较器，附升序示例。与实现及测试语义一致。✅

## 结论

本轮复核未发现缺陷：改动范围仅限 `util.go`（实现 + GoDoc）与新增 `util_test.go`，未改动 UUID 的表示/生成/解析；`Compare` 按完整 16 字节逐字节无符号字典序实现，末字节参与、三值返回、非文本/版本/时间顺序；回归测试覆盖相等、首个不同字节、尾部不同（含末字节）、反向、排序集成及完整 16 字节边界与排序性质（反对称、传递、纯函数无副作用）；公开 GoDoc 与该语义一致。rule_review 通过，本轮未做任何代码或文档改动。
