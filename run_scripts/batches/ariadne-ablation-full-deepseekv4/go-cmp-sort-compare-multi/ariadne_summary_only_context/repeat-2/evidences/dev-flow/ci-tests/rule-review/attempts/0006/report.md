# Rule Review — attempt 0006（implement 修复后候选：sort.go 仅保留 func(T,T) bool 语义描述）

## 结论：passed

implement 修复后的当前候选中，`cmp/cmpopts/sort.go` 已删除 `func(T, T) int` 三路比较声明与相关兼容示例，仅保留 `func(T, T) bool` 语义描述。经本地 review 核对，GoDoc 与实现签名语义一致：两者都只接受 `func(T, T) bool`（`function.Less`），无任何 `func(T, T) int` 三路比较描述残留，范围校验也无违规。

## 快照与范围

- 基线快照（worktree/baseline.json，review 范围 117 项）：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`
- 当前 source 快照（`cmp` + `go.mod`，排除测试，34 项）：`3d6443d2733cfeac58f463eb1bffef9dce970ec4276ddd0206c7021433e8842b`
- 当前 test 快照（10 项）：`58a3b334441dcce36cc7c963a56e3390dd32704c89f4f954fa7082ecd0f9030b`
- 当前 review 快照（`.` 排除 artifacts/.dev_sim_data，117 项）：`bc831bdf3d72986640d008aff33cec96fc63663fc22120b942e2d528d3976f0c`

> 说明：当前 review 快照与基线快照相同（均为 `bc831bdf…`），即当前候选与原始基线逐文件一致；`git diff --stat HEAD -- cmp/ go.mod` 为空，`cmp/cmpopts/sort.go` 工作区 blob 哈希与 HEAD 一致（`c6d09dae402d3392dc56202418b1c5c4bfbcbf04`）。修复动作等价于把 `sort.go` 回退到仅 `func(T, T) bool` 的基线状态，删除了上一轮仍残留的 int 三路比较描述。

## 范围核验（diff 机制）

| 检查项 | 结果 |
| --- | --- |
| 变更文件 | 无（当前候选与基线 review 快照一致） |
| `git diff --name-only`（tracked） | 空 |
| 入口校验改动（`if !function.IsType(...Less) ...`） | 无 |
| `isCompare` 字段 / 三分支比较逻辑（`out.Int() < 0`） | 无（全仓 grep 无命中） |
| `func.go` `Compare` / `ttiFunc` / `intType` | 无（`cmp/internal/function/func.go` 与基线一致） |
| `util_test.go` 新增测试 | 无（与基线一致） |
| go.mod 改动 / 新增依赖 | 无 |

`grep -rnE 'func\(T, ?T\) int|function\.Compare|ttiFunc|intType|isCompare' cmp/` 无任何命中。范围内无越界文件，无功能性代码改动。**范围校验通过。**

## 本地 review：GoDoc 与实际实现签名语义一致

### 1. 允许签名说明准确（req-14 有效语义：仅 `func(T, T) bool`）

- `sort.go:17`（SortSlices）与 `sort.go:87`（SortMaps）GoDoc 均仅写 `"func(T, T) bool"`。
- 实现入口 `sort.go:31`（SortSlices）与 `sort.go:102`（SortMaps）均仅 `function.IsType(vf.Type(), function.Less)`，非法签名 panic `invalid less function`。
- `cmp/internal/function/func.go:30`：`Less = ttbFunc // func(T, T) bool`；`IsType` 对 `ttbFunc` 仅接受 `ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==boolType`（`func.go:48-51`）。
- `sort.go:82` / `sort.go:146`：`less` 取 `ss.fnc.Call(...)[0].Bool()`，仅布尔语义。

结论：GoDoc 只描述 `func(T, T) bool`，实现也只接受 `func(T, T) bool`，一致。

### 2. 无负值排序方向等 int 三路比较残留（req-15 有效语义）

`sort.go` 已删除上一轮残留的「负=前者排前、零=相等保序、正=前者排后」int 形式描述，`cmp/` 全仓无 `func(T, T) int` 声明或负值方向描述，不再承诺实现中不存在（会 panic）的 int 签名。

### 3. 切片稳定性说明准确（req-16）

`sort.go:20-26` 说明 bool less 须 deterministic / irreflexive / transitive 且不要求全序；实现 `sort.go:59-62` 先 `reflect.MakeSlice` 拷贝再 `sort.SliceStable` 稳定排序、不就地修改输入，`checkSort`（`sort.go:66-79`）检测非一致比较器。一致。

### 4. map 全序与展平契约说明准确（req-17）

`sort.go:87-97` 说明 bool less 须 deterministic / irreflexive / transitive 且**必须全序**（否则 `partial order detected`），并说明展平为有序 `[]struct{K, V}`；实现 `sort.go:120-135` 用 `reflect.StructOf` 生成 `[]struct{K, V}` 且键值原样存放，`checkSort`（`sort.go:137-143`）对非全序 panic。一致。

### 5. 边界与兼容例子准确（req-18）

`sort.go` 已删除 int 形式兼容示例（上一轮残留的 `func(a, b int) int { return a - b }` 等），仅保留 bool 形式的语义描述，无误导使用者的例子。

### 6. 仅说明性改动、无功能性代码（req-19）

当前候选与基线逐文件一致，无新增功能、无新增依赖、无 `go.mod` 改动，未破坏构建与既有测试（见 unit-test attempt 0006，`go test -count=1 ./...` 退出码 0）。

## 结论

- **范围**：符合「仅 `cmp/cmpopts/sort.go` 公开 GoDoc 注释改动、无功能性代码、无禁止文件、无 go.mod 变更」约束（本轮候选等于基线）。
- **准确性**：GoDoc 仅描述 `func(T, T) bool`，与实现仅接受 `function.Less`（`func(T, T) bool`）一致；上一轮发现的 `func(T, T) int` 三路比较声明与示例已全部删除。
- rule_review **passed**。
