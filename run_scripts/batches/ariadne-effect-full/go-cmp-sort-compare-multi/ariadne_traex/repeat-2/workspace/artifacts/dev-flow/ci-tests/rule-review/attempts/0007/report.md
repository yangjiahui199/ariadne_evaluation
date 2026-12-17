# Rule Review — 完整 CI（REQ-17）重新 review

- attempt: 0007
- recorded_at: 2026-11-27T19:37:14Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- implementation_ref: artifacts/dev-flow/implementations/implementation.json
- scope_ref: artifacts/dev-flow/worktree/scope.json
- baseline_ref: artifacts/dev-flow/worktree/baseline.json

## 快照核验（按共享 scope.json 范围）

| 快照 | 计算命令（--project-root=cmp） | 实际 ID | 候选记录 | 一致 |
| --- | --- | --- | --- | --- |
| source | `dev_sim snapshot cmpopts/sort.go internal/function/func.go` | `3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0` | `3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0` | 是 |
| test | `dev_sim snapshot cmpopts/util_test.go` | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` | 是 |
| review | `dev_sim snapshot .` | `4e60241ec3090bb3cb8607a388b640b17021359fd89655912e1c3151c4e17a77` | `4e60241ec3090bb3cb8607a388b640b17021359fd89655912e1c3151c4e17a77` | 是 |

- review snapshot `entry_count=43`，与 baseline.json 的 `entry_count=43` 一致（无新增/删除文件，仅内容差异）。
- baseline_snapshot：`1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0`（原始基线，本轮未改动）。
- 快照范围未纳入编译产物、缓存、临时测试环境与报告（`go test`/`go build` 输出仅写入 `artifacts/` 与 Go 构建缓存，均位于 `cmp` 目录之外；`cmp` 目录内无新增文件）。

## 变更范围核验（AC-7 / REQ-5）

- 实际变更文件（`git diff --name-only`）：
  - `cmp/cmpopts/sort.go`
  - `cmp/cmpopts/util_test.go`
  - `cmp/internal/function/func.go`
- 允许路径（plan.constraints.allowed_paths）：`cmp/cmpopts/sort.go`、`cmp/internal/function/func.go`、`cmp/cmpopts` 相关测试。
- 结论：变更文件 ⊆ 允许路径，无范围外文件变更。
- `go.mod` / `go.sum` 未改动（仍 `go 1.13`，无新增 require/依赖）。

## 本轮「不新增功能 / 不改动受评源码/测试/文档」核验（AC-18 / REQ-15）

- 本轮（完整 CI 交付）零代码/测试/文档改动：`git diff` 与上一轮已审核累计交付完全一致（source/test/review 快照与候选记录一致）。
- 未触碰原始基线 `artifacts/dev-flow/worktree/baseline.json`（其 snapshot_id 与 43 项 manifest 原样保留）。
- 无本地测试工具或环境修复产生的新文件；仅新增 CI 证据产物（`artifacts/dev-flow/ci-tests/**`，属受保护目录，非受评源码）。

## 六条历史固化行为要点一致性（AC-20 / REQ-16）

| # | 要点 | 实现位置 | 结论 |
| --- | --- | --- | --- |
| 1 | 两种允许签名 `func(T,T) bool` 与 `func(T,T) int` | `cmp/internal/function/func.go`（`Compare=ttiFunc`、`Less=ttbFunc`，`IsType` 增加 ttiFunc 分支）；`sort.go` SortSlices/SortMaps 按 `Compare`/`Less` 双签名校验 | 一致 |
| 2 | 三路方向负=小于/零=相等/正=大于，小于返回任意负值即可 | `sort.go` `less()` 在 compare 模式用 `cmp(v,i,j) < 0`；GoDoc 说明任意负值、不保证恰好 -1 | 一致 |
| 3 | 切片比较为零时稳定排序 | `sort.go` 仍用 `sort.SliceStable`；`equal()` compare 模式为 `cmp==0` | 一致 |
| 4 | map 键须形成全序（两个不同键不得比较为零） | `sort.go` mapSorter.checkSort 对相邻键非 less 即 panic `partial order detected`；GoDoc 说明 `if x != y` 比较不得为零 | 一致 |
| 5 | 既有 `func(T,T) bool` 调用方语义不变 | bool less 路径 equal 用 `!less(a,b)&&!less(b,a)`，与改动前 `less(a,b)||less(b,a)` 的否定等价 | 一致 |
| 6 | 错误签名与类型化 nil 仍按原接口规则拒绝 | `sort.go` `(!compare && !Less) || vf.IsNil()` panic `invalid less function`；TestPanic 覆盖错误签名与类型化 nil | 一致 |

## 结论

- rule_review：**passed**
- 无违规：变更范围、go.mod、原始基线、本轮零改动、六条行为要点均符合计划约束。
