# Rule review：SortMaps 三路比较扩展（ci_test 本地 review）

- 阶段：`rule_review`
- 结论：`passed`（无规则违规）
- 记录时间：2026-11-27T15:44:27Z（快照在本轮重算并核验一致）

## 1. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| review_snapshot（当前） | `16d3455d799f1c4bbb709d7d1f019b7cc4c45c68f817802a562678cf98db6504` |
| source_snapshot（当前） | `8fa1f03085c73c19a0ec2bfadcd9d43eb80167a3a3872bfc60c4d778f81ba3db` |
| test_snapshot（当前） | `0a9183f4584be7b7ecea6b00bbfff5c48f1d896193d93a25f4b60ac104c4b1b2` |

- 上述三个当前快照由 `dev_sim snapshot`（version 0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围在本轮重新计算：
  - source（`cmpopts/sort.go` + `internal/function/func.go`，entry_count=2）→ `8fa1f030…`
  - test（`cmpopts/util_test.go`，entry_count=1）→ `0a9183f4…`
  - review（`.`，entry_count=43）→ `16d3455d…`
- 三者与 `artifacts/dev-flow/implementations/source.json` 记录的 ID 完全一致，确认当前工作区与实现节点产出一致、未被后续改动污染。
- `baseline_snapshot` 对应的 `artifacts/dev-flow/worktree/baseline.json` 为原版基线（sort.go `79ede0be…`、util_test.go `e356192a…`、func.go `a44f726c…`），与 `git show HEAD:` 原始文件一致，确认基线真实对应原版基线。

## 2. 变更范围核验（REQ-5 / AC-7）

`git diff HEAD --name-only` 显示实际业务变更仅限：

- `cmp/cmpopts/sort.go`（允许）
- `cmp/internal/function/func.go`（允许）
- `cmp/cmpopts/util_test.go`（`cmp/cmpopts/*_test.go`，允许）

未出现范围外业务文件变更；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 均为未跟踪框架产物，不属业务代码变更。

- `go.mod`：未变更，`go 1.13` 保持原样，无新增 `require` / 依赖；`go.sum` 未变更。满足 REQ-5 约束（允许范围：最多升到 1.21 且不加依赖；本次无需变更）。
- 变更统计（相对基线）：`sort.go` +53/-9、`util_test.go` +237/-15、`func.go` +7/-0，累计 +280/-17，均在允许文件内。

## 3. 代码正确性 review

### 3.1 `cmp/internal/function/func.go`

- 新增 `ttiFunc` 及导出常量 `Compare = ttiFunc`，语义 `func(T,T) int`；新增 `intType = reflect.TypeOf(0)`（精确 `int`）。
- `IsType` 新增分支：`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`，与文档 `func(T,T) int` 一致；变参/非函数前置判断不变。
- 既有常量 `Less/Equal/Transformer/ValueFilter/ValuePredicate/KeyValuePredicate` 语义未变。纯增量、无回归。

### 3.2 `cmp/cmpopts/sort.go` —— SortMaps 三路比较（本轮核心，REQ-7/REQ-8/REQ-9）

- `SortMaps` 先取 `vt := vf.Type()`，用 `function.IsType(vt, function.Compare)` 判定三路模式，否则回退 `function.Less`；`vf.IsNil()` 仍在同一条 `if` 中兜底 panic（`invalid less function`），nil（bool 与 int 两种）均被拦截。
- `mapSorter` 增加 `compare` 字段：
  - `less`：compare 模式用 `ms.cmp(v,i,j) < 0`；bool 模式沿用原 `v.Index(i).Field(0)/Field(1)` 调 `[0].Bool()`。
  - `cmp`：读取键字段 `v.Index(i).Field(0)`、`v.Index(j).Field(0)` 并返回 `int(…[0].Int())`，比较只作用于 map 的键。
  - `sort`：展平逻辑未改，仍 `reflect.StructOf({K,V})` 生成 `[]struct{K,V}`，`MapKeys` 循环把原始键值写入 `dst.Index(i)`，`sort.Slice` 排序后返回。展平契约（字段名 K/V、字段顺序、键值）完全保留（REQ-8）。
  - `checkSort`：沿用既有全序校验 `if !ms.less(v,i-1,i) → panic("partial order detected")`。compare 模式下若两个不同键比较返回 0，`less` 为 false 即按约定 panic，符合 AC-9。
- 三路比较仅用于排序，不改写键值；展平结果保留原始键，使后续 `cmp.Comparer`（或键的 `Equal` 方法）仍能比较这些键（REQ-9）。
- 兼容（REQ-4）：bool less 路径完全保留，既有 `SortMaps(bool less)` 行为不变；`SortSlices` 及其 `sliceSorter`（compare/less/cmp/equal）沿用上一轮已 review 通过的实现，本轮未改动其语义。
- 文档注释已同步更新：`SortMaps` 说明 `func(T,T) int` 三路比较（负=小于、零=相等、正=大于）。

### 3.3 `cmp/cmpopts/util_test.go`

- `TestOptions` 新增：
  - `SortMaps(func(x, y int) int { return x - y })`（键 1/2/3 vs 3/2/1）→ `wantEqual: true`，覆盖 REQ-7 按键排序正确性。
- 新增 `TestSortMapsCompare`：
  - `sort keys and flatten`：断言展平结果为 `[]struct{K,V}`（字段 K/V、类型 int/string、键升序、值保持），覆盖 REQ-8（AC-10）。
  - `partial order`：`func(x,y int) int { return 0 }` 触发 `partial order detected` panic，覆盖 AC-9。
  - `comparer`：`SortMaps(compareNorm)` + `cmp.Comparer(norm(a)==norm(b))` 使仅键表示不同但语义相等的两个 map 判等，覆盖 REQ-9（AC-11）。
- `TestPanic`：
  - `SortMaps(strings.Compare)` 由“panic”改为“有效”（`func(string,string) int` 现被接受），覆盖 REQ-7（AC-8）。
  - 新增/保留 `SortMaps` 无效签名与 nil 用例（nil bool、nil int、`func(string) int`、`func(int,int) string`、`func(int,int,int) int`、变参）均期望 `invalid less function`（AC-8）。
  - 同理 `SortSlices` 的 `strings.Compare` 有效、无效签名/nil panic 用例保持通过（AC-2）。
- 既有 bool less 用例（SortSlices/SortMaps、float 重复元素、NaN 非全序 panic、MyTime 非可赋值等）保持不变，未删改任何既有断言。

## 4. 结论

- 变更文件 ⊆ 允许范围；`go.mod`/`go.sum` 未变、无新依赖。
- 代码与测试实现符合 REQ-1..REQ-9 及 AC-1..AC-11。
- 未发现需要修复的规则或正确性违规。
