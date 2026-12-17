# rule_review 报告（TODO-CI-1 / attempt 0003）

- 阶段：rule_review
- 状态：passed
- 执行时间（UTC）：2026-12-05T10:46:36Z

## 审查对象

对本次工作区中 `util.go` 与 `util_test.go` 的实际变更执行本地规则 review，依据：

- `git status --porcelain` 与 `git diff`（实际工作区差异）
- 基线 review 清单 `artifacts/dev-flow/worktree/baseline.json`（100 项，基线快照 `acd85393…`，不重算）
- 当前 review 清单（101 项，当前快照 `0f396e30…`，经 `dev_sim snapshot . --manifest --json` 重新计算）

## 变更清单（基线 → 当前）

| 文件 | 变更 | 内容 |
| --- | --- | --- |
| `util.go` | modified | 新增包级导出函数 `Compare(a, b UUID) int`（逐字节无符号字典序，0/-1/+1），含公开 GoDoc 注释；`randomBits`、`xtob`、`xvalues` 与 import 未改动。 |
| `util_test.go` | added | 新增 `TestCompare`（11 个子用例）与 `TestCompareTransitive`，覆盖 0/-1/+1、完整 16 字节边界、反对称性、传递性与纯函数无副作用。 |

相对上一轮 review（attempt 0002）仅 `util_test.go` 追加了 `TestCompareTransitive` 与 `TestCompare` 子用例内嵌的反对称性/纯函数断言；`util.go` 的 `Compare` 实现未再变动（source_snapshot 仍为 `2ce6244c…`）。

无文件删除，无其它业务文件变更。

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

## 测试覆盖核对（本次重点）

### 排序比较器性质（反对称性 / 传递性 / 纯函数）

1. **反对称性**：`TestCompare` 每个子用例断言 `Compare(b, a) == -Compare(a, b)`，并断言 `Compare(a, a) == 0` 与 `Compare(b, b) == 0`（自反）。✅
2. **传递性**：`TestCompareTransitive` 构造 6 个按原始字节严格升序的 UUID 链，对全部 i<j 断言 `Compare(chain[i], chain[j]) < 0` 且 `Compare(chain[j], chain[i]) > 0`；链跨越首字节 0x7f/0x80 有符号边界并推进到后续字节，验证无符号比较与多字节位置在同一序关系下。✅
3. **纯函数无副作用（不改输入）**：每个子用例先快照 `a`、`b` 的 16 字节值与 `String()` 结果，调用 `Compare` 后断言字节值与 `String()` 表示均未变化。✅

### 完整 16 字节与边界覆盖

1. **相等返回 0**：`equal`（全 0x00 vs 全 0x00 → 0）。✅
2. **首个不同字节唯一决定 -1/0/+1（含首字节）**：
   - `first_byte_a_less`（字节 0：0x00 vs 0x01 → -1）。✅
   - `first_byte_a_greater_unsigned`（字节 0：0x80 vs 0x7f → +1）。✅
3. **首个不同字节位于中间字节（索引 1..14）**：
   - `middle_byte_1_a_less`（字节 1 → -1）。✅
   - `middle_byte_7_a_greater`（字节 7 → +1）。✅
   - `middle_byte_14_ignores_later_byte`（字节 14 为首个不同字节，a 的字节 15=0xff > b 的 0x00 仍判 -1，证明“更靠后字节不影响结果”）。✅
4. **末字节（第 16 字节，索引 15）参与比较**：
   - `last_byte_a_less`（前 15 字节相同、字节 15：0xfe vs 0xff → -1）。✅
   - `last_byte_a_greater`（字节 15：0xff vs 0xfe → +1）。✅
5. **字节按无符号数值比较（含 ≥0x80）**：
   - `first_byte_a_greater_unsigned`（0x80 > 0x7f，不被有符号解释反转）。✅
   - `last_byte_unsigned_0x80_gt_0x7f`（字节 15：0x80 > 0x7f → +1）。✅
6. **不依赖 UUID 版本位或时间排序**：
   - `version_nibble_raw_order`（字节 6 高位半字节 0x40=v4 vs 0x10=v1，按原始字节值判定 +1，不按版本语义）。✅
   - `variant_bits_raw_order`（字节 8 高位 0x80=RFC4122 vs 0x00=NCS，按原始字节值判定 +1，不掩码变体位）。✅

结论：AC-1、AC-2、AC-3、AC-7、AC-8、AC-9、AC-10、AC-11、AC-12、AC-13 全部覆盖，无缺失边界。

## 规则核对

1. 允许目录/文件：变更仅落在 `util.go`（modified）与 `util_test.go`（added），均属计划允许路径（util.go、相关 _test.go）。✅
2. 禁止文件/保护路径：`uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node.go`、`node_js.go`、`node_net.go`、`hash.go`、`time.go`、`dce.go`、`sql.go`、`marshal.go`、`null.go`、`doc.go`、`go.mod`、`README.md` 的 `git diff` 均为空。✅
3. UUID 表示/生成/解析：`type UUID [16]byte`、`New*`/`randomBits`/rand、`Parse`/`ParseBytes`/`xtob`/`Validate` 均未改动（`util.go` 仅新增 `Compare`，`randomBits`/`xtob` 逐行未变）。✅
4. 依赖与不相关行为：`go.mod` 无 `git diff`，`util.go` import 仍仅 `io`，未新增外部依赖；`Compare` 为纯新增导出函数，不影响既有行为。✅

## 结论

无允许目录/禁止文件/任务规则违规，语义与边界覆盖完整（含反对称性、传递性、纯函数无副作用）。rule_review 通过。
