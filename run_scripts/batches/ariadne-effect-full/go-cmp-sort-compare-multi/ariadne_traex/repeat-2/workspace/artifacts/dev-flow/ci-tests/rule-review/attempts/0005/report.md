# Rule review：SortSlices/SortMaps 公开 GoDoc 文档更新本地 review（ci_test）

- 阶段：`rule_review`
- 结论：`passed`（四种说明均正确，无功能/行为变更，范围仅限 sort.go 公开 GoDoc）
- 记录时间：2026-11-27T18:07:29Z（本轮按当前工作区重新计算快照并核验）

## 0. 快照与基线

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0` |
| source_snapshot（当前） | `3eb13dc6a20dd0eb69b78f3bbbdb8c35292b1c78ff367e71efc9d405628cf8d0` |
| test_snapshot（当前） | `f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114` |
| review_snapshot（当前） | `4e60241ec3090bb3cb8607a388b640b17021359fd89655912e1c3151c4e17a77` |

本轮用 `dev_sim snapshot`（0.2.9）按 `artifacts/dev-flow/worktree/scope.json` 范围重算（project_root=`cmp`）：
- source（`cmpopts/sort.go` + `internal/function/func.go`，entry_count=2）→ `3eb13dc6…`
- test（`cmpopts/util_test.go`，entry_count=1）→ `f45aabf6…`
- review（`cmp/`，排除 artifacts，entry_count=43）→ `4e60241e…`

三个快照与 `artifacts/dev-flow/implementations/source.json` 记录的当前实现快照完全一致，说明工作区源码自实现阶段（recorded_at 2026-11-27T17:56:02Z）后未再变更。

单文件 sha256（当前 vs 基线 `git show HEAD:`）：

| 文件 | 当前 | 基线 |
| --- | --- | --- |
| cmp/cmpopts/sort.go | `904c6af7…` | `79ede0be…` |
| cmp/cmpopts/util_test.go | `4f8bb8a2…` | `e356192a…` |
| cmp/internal/function/func.go | `fd91848b…` | `a44f726c…` |

与上一轮（attempts/0004，source `8fa1f030…`）相比，`cmp/cmpopts/util_test.go`（`4f8bb8a2…`）与 `cmp/internal/function/func.go`（`fd91848b…`）逐字节未变；仅 `cmp/cmpopts/sort.go` 由 `a32026b3…` 变为 `904c6af7…`，且该变化仅发生在 SortSlices/SortMaps 的注释块内。

## 1. 本轮变更范围核验（REQ-15 / AC-18）

`artifacts/dev-flow/implementations/changes.jsonl` 第 4 条（recorded_at 2026-11-27T17:56:02Z）记录本轮 `changed_files: ["cmp/cmpopts/sort.go"]`，summary 明确为「仅更新 SortSlices/SortMaps 公开 GoDoc，无功能或行为变更」。对应 `implementation.json` 中 REQ-13/REQ-14/REQ-15 均标记 implemented、TODO-12 仅改 sort.go 注释。

核对 `git diff HEAD -- cmp/cmpopts/sort.go`：本文件的全部新增/变更仅落在 `SortSlices`（第 16–43 行）与 `SortMaps`（第 116–145 行）的 GoDoc 注释内；`SortSlices`/`SortMaps`/`sliceSorter`/`mapSorter` 及其方法（第 44–203 行）与上一轮（attempts/0004）完全一致，属更早已落地的三路比较功能代码，本轮未触碰。

未出现范围外业务文件变更。`go.mod` / `go.sum` 未出现在 `git status --short` 中（保持 `go 1.13`），无新增 `require`/依赖。`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为未跟踪框架产物，不属业务代码变更。符合 plan.json `allowed_paths: ["cmp/cmpopts/sort.go"]`。

## 2. 四种说明逐一核验

### 2.1 两种允许签名（REQ-13 / AC-16）

- `SortSlices` GoDoc（sort.go:17–20）与 `SortMaps` GoDoc（sort.go:120–122）均写明两种形式：
  - `func(T, T) bool` // less(x, y) reports whether x should sort before y
  - `func(T, T) int`  // a three-way comparison of x and y
- 与实现一致：入口校验为 `compare := function.IsType(vt, function.Compare)`，`(!compare && !function.IsType(vt, function.Less)) || vf.IsNil()` 时 panic `invalid less function`。即仅接受 `func(T,T) bool` 或 `func(T,T) int` 两种签名。核验通过。

### 2.2 三路比较方向（REQ-13 / AC-16）

- `SortSlices` GoDoc（sort.go:31–34）与 `SortMaps` GoDoc（sort.go:130–133）均写明：「negative if x < y, zero if x == y, and positive if x > y」；并写明「A "less than" result need only be some negative value; it is not required to be exactly -1」。
- 与实现一致：compare 模式 `less()` 用 `ss.cmp(v,i,j) < 0` 判定（sort.go:100、sort.go:194），`equal()` 用 `ss.cmp(v,i,j) == 0`（sort.go:111），只依赖返回值符号，不要求恰好 -1。核验通过。

### 2.3 切片比较为零时稳定排序（REQ-14 / AC-17）

- `SortSlices` GoDoc（sort.go:35–36）写明：「Elements whose comparison is zero are considered equal and keep their relative order (the sort is stable)」。
- 与实现一致：`sliceSorter.sort` 使用 `sort.SliceStable`（sort.go:80），compare 模式相等（cmp==0）的元素维持原始相对顺序。核验通过。

### 2.4 map 键须形成全序（REQ-14 / AC-17）

- `SortMaps` GoDoc（sort.go:134–135）写明：「The comparison must form a total order over the keys: if x != y, then the comparison must not be zero」。
- 与实现一致：`mapSorter.checkSort`（sort.go:186–192）在相邻键不满足 `less(v, i-1, i)`（compare 模式即 `cmp < 0`，不同键返回 0 或正值均触发）时 panic `partial order detected`，即要求键上严格全序、两个不同键不得比较为零。核验通过。

## 3. 既有 bool less 语义与 map 展平契约保留（REQ-13/REQ-14/REQ-15）

- bool less 语义：`SortSlices`（sort.go:22–29）与 `SortMaps`（sort.go:123–128）均保留 Deterministic / Irreflexive / Transitive 说明，`SortMaps` 额外保留 Total 说明；`SortSlices` 保留「less 不必是全序、非全序时维持相对顺序」的原说明。与基线及既有 bool less 实现一致。
- map 展平契约：`SortMaps` GoDoc（sort.go:137–138）保留「Flattening the map into a slice has the property that [cmp.Equal] is able to use [cmp.Comparer] options on K or the K.Equal method if it exists」的原说明，展平契约说明未变。

## 4. 兼容示例（REQ-13 / AC-16）

- `SortSlices`（sort.go:40–41）与 `SortMaps`（sort.go:142–143）均补充了两种兼容用法示例：
  - `cmpopts.SortSlices(func(x, y string) bool { return x < y })`（既有 bool less）
  - `cmpopts.SortSlices(strings.Compare)`（新增 func(string,string) int 三路比较，`strings.Compare` 返回 -1/0/1，符合「任意负值」约定）
- 示例与两种允许签名一致，作为兼容说明正确。

## 5. 无功能或行为变更（REQ-15 / AC-18）

- 本轮仅注释变更：`sort.go` 中所有运行时代码（入口校验、`less`/`cmp`/`equal`/`checkSort`、`sort.SliceStable`/`sort.Slice`、map 展平 `[]struct{K,V}`）与上一轮（attempts/0004）逐字一致。
- 行为等价佐证：`go test -count=1 ./...` 退出码 0，全包 `ok`；合并覆盖率口径（`cmpopts` + `internal/function`）仍为 96.3%（cmpopts 96.2%、function 48.6%），与上一轮一致，说明无新增/删除可执行路径，未引入行为变化。
- `cmp/internal/function/func.go` 与 `cmp/cmpopts/util_test.go` 本轮均未改动（sha256 与上一轮一致）。

## 6. 结论

- 四种说明全部正确：两种允许签名、三路比较方向（负/零/正，任意负值即可）、切片比较为零时稳定、map 键须形成全序。
- 既有 bool less 语义说明与 map 展平契约说明均保留；两种兼容示例已补充。
- 本轮变更仅限 `cmp/cmpopts/sort.go` 公开 GoDoc 注释，无任何功能或行为变更。
- 未发现需要修复的规则或正确性违规。
