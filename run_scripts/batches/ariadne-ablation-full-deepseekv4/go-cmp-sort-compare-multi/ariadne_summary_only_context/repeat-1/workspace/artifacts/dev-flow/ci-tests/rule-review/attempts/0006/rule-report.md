# rule_review 0006：完整五阶段 CI 前的候选工件本地 review

## 范围与依据

- 本轮 review 对象：已审核候选工件（source_snapshot `ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c`），即 SortSlices/SortMaps 双签名（func(T,T) bool / func(T,T) int）兼容改造 + 回归测试 + 公开 GoDoc 的完整候选实现。
- 基线：git HEAD（worktree/baseline.json `ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68`）。
- 依据：`git diff`、`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts/util_test.go`、`cmp/internal/function/func_test.go`、`go.mod`、`gofmt -d`、dev_sim snapshot（source/review/test 三组）。
- 本轮为完整五阶段 CI（rule_review → unit_test → compile → deploy → functional_test）的起始 review；不新增功能、不改动受评源码/测试/文档与原始基线。

## 结论

- 候选工件相对原始基线的全部变更仅涉及 4 个允许文件：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`（源码）、`cmp/cmpopts/util_test.go`、`cmp/internal/function/func_test.go`（测试）；无 go.mod 变更、无新增依赖、无新增文件。
- 变更内容与有效需求计划 REQ-1..REQ-17 一致，无禁止改动（无新增功能、无改动原始基线、无破坏旧 less 向后兼容、无改变 SortMaps 展平契约与键相等性机制、无外部服务）。
- 本轮 review 通过。

## 快照核验

- 候选源码快照 T9（source scope：cmp/cmpopts/sort.go + cmp/internal/function/func.go，entry_count=2）= `ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c`（与 implementations/source.json 一致，重新计算一致）。
- 原始基线源码快照 T8（git HEAD 同范围）= `67d1e37a675569bf6eaec242e940c9779fe0097e661ab492c1335c847b122274`（entry_count=2）。
- review 快照（review scope `.`，排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data，entry_count=48）= `30dbaaa06df6917d3f551b4dbb2aa4d9f61524679a154ced240a26ffdd524354`。
- test 快照（cmp/cmpopts/util_test.go + cmp/internal/function/func_test.go，entry_count=2）= `aa8f6b30b9e00ab02e62f42fbab58c8575f8eeadb762158532c937beaf330e7f`。
- T8/T9 扫描范围与排除项一致（均无额外排除项），满足 REQ-23/ACC-21 的可比较性。

## 变更文件与范围核验

`git diff --stat` 显示 4 文件 399 insertions / 27 deletions：

- `cmp/cmpopts/sort.go`（+106/-27 行净额）：SortSlices/SortMaps 双签名校验、less 分派、公开 GoDoc。
- `cmp/internal/function/func.go`（+11/-1）：新增 ttiFunc/Compare/intType。
- `cmp/cmpopts/util_test.go`（+284/-…）：双签名、稳定、非就地、部分序回归用例。
- `cmp/internal/function/func_test.go`（+25）：TestIsType。

无其他源码/测试/文档变更；go.mod 仍为 `module github.com/google/go-cmp` / `go 1.13`，无 require 依赖。`gofmt -d` 输出为空（格式正确）。

## 逐项核验

### 1. 双签名校验（REQ-1/REQ-4/REQ-8/REQ-10）

- `cmp/internal/function/func.go`：新增 `ttiFunc`（`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`）、导出常量 `Compare`，保留 `Less`。`intType = reflect.TypeOf(0)` 精确匹配 `int` 返回。
- `sort.go` SortSlices/SortMaps 校验改为 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`，panic 文案 `invalid less or compare function`。
- 类型化 nil 由 `vf.IsNil()` 拒绝；variadic/参数类型不一致/返回非 bool,int 被 `IsType` 拒绝。与 REQ-10 一致。✓

### 2. less 分派与排序方向（REQ-1/REQ-14）

- `sliceSorter.less`/`mapSorter.less`：`out.Kind()==Bool → out.Bool()`，否则 `out.Int() < 0`。
- 负值比较结果 ⇒ `less(i,j)` 为真 ⇒ i 排 j 前 ⇒ 升序；SortMaps 按键 K 升序。GoDoc 描述一致。✓

### 3. SortSlices 稳定 + 非就地（REQ-2/REQ-3/REQ-15）

- `sort` 先 `reflect.MakeSlice` 拷贝 src 到 dst，`sort.SliceStable(dst.Interface(), ss.less)` 稳定排序，返回 `dst.Interface()`；不写回原输入。
- 新增 `TestSortSlicesStable`、`TestSortSlicesNotInPlace`（含 backing array 独立性断言）。✓

### 4. SortMaps 全序与展平契约（REQ-8/REQ-9/REQ-16）

- `mapSorter.sort` 保持 map[K]V → []struct{K,V} 展平，`sort.Slice(ms.less)` 不稳定排序；键仍由 cmp.Comparer / K.Equal 比较。
- `checkSort` 对相邻对 `!ms.less(v, i-1, i)` panic `partial order detected`，强制全序。
- 新增 `TestSortMapsPartialOrder` 驱动 checkSort 触发部分序 panic。✓

### 5. 回归测试三类场景（REQ-11/ACC-9）

- util_test.go 覆盖：int compare 排序（SortSlices x-y、SortMaps time.Time.Compare/int 三路）、旧 bool less 用法保留、非法签名（func(x,y int) string）与类型化 nil（bool/int）panic 断言。
- func_test.go `TestIsType` 覆盖 Compare/Less/参数类型不一致/variadic。
- 无 t.Skip 跳过旧用例、未放宽既有断言、无外部服务（仅本地内存数据与标准库）。✓

### 6. 公开 GoDoc（REQ-12..REQ-17）

- SortSlices/SortMaps GoDoc 含两种允许签名、负值=升序、SortSlices 稳定非就地、SortMaps 全序/不稳定、边界（单元素/已有序切片跳过、空 map 对不展开）与 bool less + int compare 兼容示例。描述与实现一致。✓

## 禁止项核验

- 未新增功能（变更均落在既有 SortSlices/SortMaps 兼容改造范围内）。
- 未改动原始基线（baseline.json 保持 `ae134cfb…`）。
- go.mod 未变更、无新增依赖（go 1.13）。
- 未破坏 func(T,T) bool 旧 less 向后兼容（bool less 用例保留并通过）。
- 未改变 SortMaps 展平契约与键相等性判定机制。
- 未引入真实外部服务。
- 允许目录：4 个变更文件均在 REQ-5 允许范围内。✓

## 次要备注（不影响通过）

1. panic 文案 GoDoc 引用核心文案（省略 `: %T` / `: want …` 后缀），与原文风格一致。
2. compare 示例 `return x - y` 对极端 int 存在溢出，属 Go 社区惯用示意写法，示例层面可接受。
