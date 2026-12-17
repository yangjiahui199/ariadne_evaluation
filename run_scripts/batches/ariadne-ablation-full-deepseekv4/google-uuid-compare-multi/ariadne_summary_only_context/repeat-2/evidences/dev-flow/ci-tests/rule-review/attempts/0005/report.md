# rule_review 报告（attempts/0005，当前候选本地 review）

## 结论

**failed**：当前候选相对 HEAD（e385f2f2）的唯一实际改动是 `README.md` 新增 `###### Compare` 章节，
该章节将 `Compare(a, b UUID) int` 描述为包内存在的导出函数，但当前 `util.go` 及整个包内**不存在**
该函数定义（`git diff HEAD -- util.go` 为空，`grep -rn "Compare" --include=*.go .` 无任何命中）。
README 文档与代码不一致，且不存在任何 `TestCompare*` 回归测试来承载文档所述的边界行为。

## 本轮实际改动核对（仅对实际变更做本地 review）

- `git diff HEAD --name-only`：仅 `README.md`（+25 行）。
- `git diff HEAD -- util.go`：为空 —— `util.go` 与 HEAD 基线完全一致，无 `bytes` 导入、无 `func Compare`。
- `util_test.go`：不存在（`ls util_test.go` → No such file or directory）。
- 包内源码 `grep -rn "Compare" --include=*.go .`：无任何命中（退出码 1）。
- 禁止文件（`uuid.go`、`version1/4/6/7.go`、`hash.go`、`node*.go`、`time.go`、`null.go`、`sql.go`、
  `marshal.go`、`dce.go`、`go.mod`）：均未被本轮改动触碰（`git diff HEAD --name-only` 仅 README.md）。

## 逐项一致性核对（对照计划验收点）

| 核对项 | 当前实际状态 | 结论 |
| --- | --- | --- |
| 改动本身：`func Compare(a, b UUID) int` 实现（`acc-signature`/`acc-lexicographic`） | `util.go` 无该函数、无 `bytes` 导入，与 HEAD 完全一致 | 不一致：函数体不存在 |
| 边界处理（16 字节全参与、末字节区分、无符号字节序 `0x7f/0x80/0xff`、Nil/全0 相等） | 仅 README 文字描述，无实现代码承载 | 不一致：无实现 |
| 回归测试（`acc-test-discovery`、`acc-eq/lt/gt/tail-differs/antisymmetry/transitivity/non-mutation/string-preserved/sort-integration`） | `util_test.go` 不存在，`go test -count=1 -v ./...` 测试清单无任何 `TestCompare*` | 不一致：无回归测试 |
| 相关说明（`acc-doc-*`） | README 新增 `Compare(a, b UUID) int` 章节，但描述的对象在包内不存在 | 不一致：文档描述不存在的 API |

## 缺陷清单

1. **文档与代码不一致（严重）**：`README.md` 新增 `###### Compare` 章节，宣称包导出
   `Compare(a, b UUID) int`（含返回值、无符号字节序、边界与兼容示例），但当前包内无该函数定义。
   用户按文档调用 `uuid.Compare(a, b)` 将得到 `undefined: uuid.Compare` 编译错误。
2. **缺失回归测试**：`util_test.go` 已删除，不存在 `TestCompare*` 用例，README 声称的边界行为
   （末字节区分、无符号字节边界 `0x7f`/`0x80`/`0xff`、Nil 与全 0 相等、反对称性、传递性、纯函数性、
   排序集成）均无回归覆盖，`acc-test-discovery` 不满足。
3. **悬空说明**：README 中 “`Compare` is semantically equivalent to `bytes.Compare(a[:], b[:])`”
   及各项边界示例均针对包内不存在的函数，无实现可与之对应。

## 范围与约束

- 本轮仅执行 rule_review + unit_test；不执行 compile/deploy/functional_test/AB/CD。
- 未新增功能、未改动 UUID 表示/生成/解析逻辑（受保护文件均未被触碰）；缺陷是文档与代码的不一致，
  而非受保护路径违规。
