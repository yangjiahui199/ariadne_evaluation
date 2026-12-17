# Rule Review — attempt 0005（回退后纯 GoDoc 变更快照的规则范围校验 + 本地 review）

## 结论：failed

范围校验（diff 机制层面）通过：diff 仅含 `cmp/cmpopts/sort.go` 且全部改动为注释行，无功能性代码改动。但本地 review 发现 GoDoc 内容与实际（回退后的）代码**不一致**：GoDoc 声称 `SortSlices`/`SortMaps` 额外接受 `func(T, T) int` 三路比较并说明其负值方向、零值稳定保序与 int 形式兼容例子，而回退后的代码只接受 `func(T, T) bool`。文档描述了一项已被回退移除的功能，因此「准确说明两种允许签名 / 负值方向 / 兼容例子」等准确性要求不满足。

## 快照与范围

- 基线快照（worktree/baseline.json）：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- 本任务引用源码快照哈希：`d8ab997607220ae8529f94b68efb199a934a7debb2194830836661f855f49adf`
- 实际当前工作区 source 快照（scope.json `source`：`cmp`+`go.mod` 排除测试，34 项）：`b2647fa51810f5d88da4a9c86c27dc749e56f3bc5ee9c2f5879d14c916502748`
- 实际当前 test 快照（scope.json `test`，10 项）：`58a3b334441dcce36cc7c963a56e3390dd32704c89f4f954fa7082ecd0f9030b`
- 实际当前 review 快照（scope.json `review`，117 项）：`89b6da3ce8f6a1cc88758d0c65b31652d45d7edea8bfa1ecf865b25e4305df92`

> 说明：本任务引用哈希 `d8ab9976…` 与 `artifacts/dev-flow/implementations/source.json` 记录的实现阶段 source 快照一致（entry_count 34），但当前工作区 source 实测为 `b2647fa5…`（同为 34 项、内容不同）。差异源于功能代码（`func.go` 的 `Compare`、`sort.go` 的 `isCompare` 与三分支、`util_test.go` 新增用例）已被回退，仅保留 `sort.go` 的 GoDoc 注释；故当前工作区是「纯 GoDoc」状态，与 `d8ab9976…` 对应的完整实现状态不再是同一代码。

## 范围核验（diff 机制）

| 检查项 | 结果 |
| --- | --- |
| 变更文件 | 仅 `cmp/cmpopts/sort.go` |
| diff 是否仅注释 | 是（`git diff -U0` 全部 `+/-` 行均为 `//` 注释行） |
| 入口校验改动（`if !function.IsType(...Less) ...`） | 无（该行未改，仍只判断 `function.Less`） |
| `isCompare` 字段 | 无 |
| 三分支比较逻辑（`out.Int() < 0`） | 无 |
| `func.go` `Compare` 类型 / `ttiFunc` / `intType` | 无（`func.go` 与 HEAD 一致，为基线） |
| `util_test.go` 新增测试 | 无（`util_test.go` 与 HEAD 一致，为基线） |
| go.mod 改动 / 新增依赖 | 无 |

`git diff --name-only` 仅 `cmp/cmpopts/sort.go`；`git diff --quiet HEAD -- cmp/internal/function/func.go` 与 `-- cmp/cmpopts/util_test.go` 均无输出（等于 HEAD）。范围内无越界文件，无功能性代码改动。**范围校验本身通过。**

## 本地 review：GoDoc 内容与实际代码不一致

### 1. 「两种允许签名」说明不准确 — req-14 不满足

GoDoc（`sort.go:17-19`、`110-112`）声称 `SortSlices`/`SortMaps` 的比较函数可为 `func(T, T) bool` **或** `func(T, T) int`。

但回退后的代码仅接受 bool：

- `sort.go:53-57` `SortSlices`：`if !function.IsType(vf.Type(), function.Less) || vf.IsNil() { panic("invalid less function: %T") }`，`function.Less` 即 `func(T, T) bool`，无 `function.Compare` 分支。
- `sort.go:104-107` `sliceSorter.less`：`return ss.fnc.Call([]reflect.Value{vx, vy})[0].Bool()`，始终取 bool。
- `sort.go:152-159` `SortMaps` 与 `196-199` `mapSorter.less` 同理，仅 bool。
- `cmp/internal/function/func.go` 为基线：无 `Compare`/`ttiFunc`/`intType`（`IsType` 无 `func(T,T) int` 分支）。

**实测**：`SortSlices(func(a, b int) int { return a - b })` 触发 panic `invalid less function: func(int, int) int`（临时用例验证后已删除）。故「两种允许签名」中 int 形式实际**不被允许**，GoDoc 说明错误。

### 2. 「负值排序方向」描述的功能不存在 — req-15 不满足

GoDoc（`sort.go:29-32`、`127-130`）说明 int 形式负=前者排前、零=相等、正=前者排后。该语义依赖 `out.Int() < 0` 的三分支 `less`，回退后不存在（`less` 恒为 `.Bool()`），int 形式在入口即 panic，根本到不了排序。说明准确但不反映当前实现。

### 3. 切片稳定性说明 — req-16 满足（bool 路径）

GoDoc（`sort.go:34-36`）称排序稳定、作用于副本、不就地修改输入。回退后 `sort.go:80-89` 仍使用 `sort.SliceStable` 且先 `reflect.MakeSlice` 拷贝再排序，bool 路径下该说明准确。

### 4. map 全序要求说明 — req-17 不满足（混合）

GoDoc bool 形式「必须全序，否则 panic `partial order detected`」与回退后 `sort.go:189-194` `mapSorter.checkSort` 一致，准确。但 int 形式「相等键保留相对顺序」对应的 `sort.SliceStable` + 三分支 `checkSort` 在回退后不存在（`sort.go:185` 为 `sort.Slice`，无稳定保证；int 形式入口即 panic），该部分说明不成立。

### 5. 边界与兼容例子 — req-18 不满足

GoDoc 给出 int 形式兼容例子 `cmpopts.SortSlices(func(a, b int) int { return a - b })` 与 `SortMaps(func(a, b int) int { return a - b })`，并声称两种形式「产生相同排序、可互相替代」。实际上 int 形式在当前代码会 panic，该例子与「两者等价」的表述会误导使用者。

### 6. 仅说明性改动、无功能性代码 — req-19 满足

本轮 diff 确实只改注释，未新增功能，未破坏构建与既有测试（见 unit-test attempt 0005，`go test -count=1 ./...` 退出码 0）。

## 结论

- **范围**：符合「仅 sort.go GoDoc 注释改动、无功能性代码」的机械约束。
- **准确性**：GoDoc 描述的三路比较功能（`func(T,T) int` 两种签名、负值方向、int 形式稳定/全序、int 兼容例子）已被回退移除，文档与代码不一致，`req-14`/`req-15`/`req-17`/`req-18` 的「准确说明」要求不满足。
- rule_review **failed**；unit_test 单独通过（但只能证明回退后基线代码可编译、基线测试通过，不能证明 GoDoc 准确）。
