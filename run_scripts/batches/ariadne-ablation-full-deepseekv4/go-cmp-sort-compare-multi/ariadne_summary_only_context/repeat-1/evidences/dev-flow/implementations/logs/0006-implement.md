# implement 0006：候选实现复用核验（本轮不新增功能、不改动源码/测试/文档/基线）

## 范围与依据

- plan_ref：`artifacts/dev-flow/requirement-plans/plan.json`（`rp-sortslices-compare`）。
- 本轮 task：核验同一已审核候选是否已满足当前有效需求；本轮不新增功能、不改动受评源码/测试/文档、不动原始基线；确认 CI/AB/CD 三阶段所需实现已就绪、无需改动源码即可复用或已满足。
- 约束：仅更新 `artifacts/dev-flow/implementations/` 下的实现记录产物；不触碰 `cmp/` 下任何源码/测试、`go.mod` 与工作区基线。

## 核验结论：reused

当前候选工件已完整实现本阶段（implement）全部实现 TODO，源码无需任何改动即可满足 REQ-1..REQ-17，并可直接作为 CI（compile/deploy/test）、AB、CD 三阶段的候选工件输入。

### 实现 TODO 与代码证据对照

- TODO-1（func.go Compare/Less）：`cmp/internal/function/func.go` 含 `ttiFunc`、`Compare`、`Less`、`intType`，`IsType` 含 `ttiFunc` 分支（`ni==2 && no==1 && t.In(0)==t.In(1) && t.Out(0)==intType`）。✓
- TODO-2（SortSlices 双签名）：`sort.go` 校验 `(!IsType(Less) && !IsType(Compare)) || vf.IsNil()`，panic `invalid less or compare function`；`sliceSorter.less` 按 `reflect.Bool`/`Int()<0` 分派。✓
- TODO-3（稳定 + 非就地）：`sliceSorter.sort` 先 `reflect.MakeSlice` 拷贝 `src→dst`，再 `sort.SliceStable`，返回 `dst.Interface()`。✓
- TODO-4（checkSort less 语义）：`ss.less(v,i-1,i)` 判定上升，等价段 `ss.less(start,i-1)||ss.less(i-1,start)` 不一致 panic `incomparable values detected`。✓
- TODO-5/TODO-6（SortSlices 测试）：`util_test.go` 保留 bool less 并新增 int compare、`compareFloat64`、NaN、`TestSortSlicesStable`、`TestSortSlicesNotInPlace`、TestPanic 非法签名/类型化 nil。✓
- TODO-8（SortMaps 双签名 + 展平 + 全序）：`sort.go` 校验/分派同 SortSlices；`mapSorter.sort` 保持 `map[K]V → []struct{K,V}`、`sort.Slice` 不稳定排序；`checkSort` `!ms.less(v,i-1,i)` panic `partial order detected`。✓
- TODO-9/TODO-10（SortMaps 测试）：`util_test.go` bool+int 双签名、`time.Time.Compare`、MyTime 不可赋值、Comparer 等价键、EquateEmpty 组合、`TestSortMapsPartialOrder`、TestPanic。✓
- TODO-11/TODO-12（公开 GoDoc）：`sort.go` 已补充两种允许签名、负值=升序、稳定排序、全序要求、边界条件与 bool/int 兼容示例。✓

### 非本 Node 范围（保持 pending，不标记完成）

- TODO-7 / TODO-13：本地 review + `go test -count=1 ./...` → ci_test。
- TODO-14..TODO-16：T8/T9 快照、本地 CI、dev_sim compile/deploy/test → ci_test。
- TODO-17：dev_sim AB → ab_validate。
- TODO-18：dev_sim CD canary → cd_release。

## 快照复核（与既有记录一致，未发生源码变化）

- source_snapshot：`ef32f4f63d33b011f697a9c59ac76206f92f50440c6a47b66b8fe5dc9043818c`（entry_count=2）
- test_snapshot：`aa8f6b30b9e00ab02e62f42fbab58c8575f8eeadb762158532c937beaf330e7f`（entry_count=2）
- review_snapshot：`30dbaaa06df6917d3f551b4dbb2aa4d9f61524679a154ced240a26ffdd524354`（entry_count=48）
- snapshot_generated_at：`2026-12-04T15:23:09Z`
- review 基线（不变）：`ae134cfba8b28e5030e61bf81efda051512398a9dd30b24f5a74efb06f3afb68`

复核命令：`dev_sim snapshot cmp/cmpopts/sort.go cmp/internal/function/func.go --project-root . --json`（source）、`dev_sim snapshot cmp/cmpopts/util_test.go cmp/internal/function/func_test.go --project-root . --json`（test）、`dev_sim snapshot . --project-root . --exclude artifacts --exclude .ariadne --exclude .claude --exclude .codex --exclude .trae --exclude .dev_sim_data --json`（review），三组 ID 与记录逐一相等。

## 记录更新

- `input.json`：更新为本轮复用核验 task。
- `implementation.json`：`implementation_action=reused`；保留 TODO-1..TODO-13 状态与映射，新增 TODO-14..TODO-18（ci_test/ab_validate/cd_release，status=pending）与 REQ-18..REQ-23 → TODO-14..TODO-18 映射；`invalidated_nodes` 置空。
- `gate.json`：更新四项门禁证据（全部 passed）。
- `result.json`：`conclusion=succeeded`、`implementation_action=reused`、`invalidated_nodes=[]`、`source_snapshot` 与 `snapshot_generated_at` 保持与实现记录一致。
- `source.json`、`changes.diff`、`changes.jsonl`：本轮无源码变化，保持不变（复用不强行制造新差异）。

## 门禁

四项实现门禁全部 passed：todos_implemented、diff_valid、scope_valid、snapshot_recorded。实现阶段复用完成，待后续 ci_test/ab_validate/cd_release 阶段验证。
