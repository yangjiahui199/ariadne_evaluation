# rule_review 0004：本地规则 review

## 结论

passed。实际变更仅限 `util.go` 与 `util_test.go`，均在允许范围；未修改 UUID 表示/生成/解析；依赖与不相关行为不变；本轮新增回归完整覆盖要求场景且未跳过旧用例、未放松断言、未引入真实外部服务。

## 1. 变更边界

`git status --porcelain` 显示的源码变更仅两处：

- `M util.go`（已跟踪，8 行新增）
- `?? util_test.go`（新增，未跟踪）

其余未跟踪目录（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`）为工作流/证据基础设施，非源码。`go.mod`、`go.sum` 均未改动（`git diff -- go.mod go.sum` 为空）。

`git diff -- util.go` 为：

- 新增标准库导入 `bytes`
- 新增导出函数 `Compare(a, b UUID) int`，实现为 `bytes.Compare(a[:], b[:])`，并附公开 GoDoc。

未触及 `uuid.go`、`version*.go`、`node*.go`、`marshal.go`、`sql.go`、`time.go`、`hash.go`、`dce.go`、`null.go` 及任何既有 `_test.go`。

## 2. 不变性核对

- UUID 表示：`uuid.go` 的 `type UUID [16]byte` 未改动。
- 生成逻辑：`randomBits` 等未改动。
- 解析逻辑：`xvalues`/`xtob` 未改动。
- 依赖：仅新增标准库 `bytes`，`go.mod` 仅 `module github.com/google/uuid` 且无 `require`，无新增外部依赖。
- 不相关行为：`Compare` 为纯新增函数，不影响既有符号与行为。

## 3. 本轮新增回归覆盖核对

| 要求场景 | 证据 | 状态 |
| --- | --- | --- |
| 相等 | `TestCompare/equal`（want 0）、`TestCompareAntisymmetric/equal` | 覆盖 |
| 首个不同字节 | `TestCompare/first_byte_less`、`first_byte_greater` | 覆盖 |
| 尾部不同（末字节参与） | `TestCompare/last_byte_less`、`last_byte_greater`（索引 15） | 覆盖 |
| 反向比较 | `TestCompareAntisymmetric`（`sign(Compare(a,b)) == -sign(Compare(b,a))`） | 覆盖 |
| 排序集成 | `TestCompareSortingIntegration`（`sort.Slice` + `Compare<0`，断言非降序且为纯置换） | 覆盖 |

## 4. 未跳过旧用例、未放松断言、未引入外部服务

- `util_test.go` 不含 `t.Skip`/`t.SkipNow`/`t.Skipf`。
- `seq_test.go` 中 `TestClockSeqRace` 的 `t.Skip("skipping regression tests")` 为上游既有、由 `-regressions` flag 门控的回归测试，本轮未改动该文件，非本轮引入的跳过。
- 断言为严格等值/符号/全序检查（`got != want`、`sign(ab) != -sign(ba)`、`> 0` 判序），未放松。
- 仅使用标准库 `sort`/`testing`/`bytes`，无网络、无真实外部服务。
