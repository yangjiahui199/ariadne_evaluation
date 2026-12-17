完成。

本轮 `requirement_plan`（复核累计交付）已执行并落盘：

**复核结论**：逐项 review 累计改动，未发现缺陷，未新增功能或改动。
- `cmp/cmpopts/sort.go` — `SortSlices`/`SortMaps` 同时接受 `func(T,T) int`（`function.Compare`）与 `func(T,T) bool`（`function.Less`），`vf.IsNil()` 拒绝类型化 nil；slice 用 `sort.SliceStable` 稳定排序、副本排序不改原输入；map 按键 K 排序、`checkSort` 在 `!less`（compare>=0）时 panic 检测 partial order，展平为 `[]struct{K,V}`；GoDoc 四种说明与兼容示例齐全。
- `cmp/internal/function/func.go` — 新增 `ttiFunc`/`Compare` 类型识别。
- `cmp/cmpopts/util_test.go` + `sort_test.go` — 覆盖 int 比较、bool less、错误签名与类型化 nil 拒绝（`TestSortSlicesSortMapsRegression` 17 子测试）。

**UT**：`go test -count=1 ./...` 退出码 0（`ok cmp`、`ok cmp/cmpopts`、`ok cmp/internal/diff`、`ok cmp/internal/function`、`ok cmp/internal/value`，其余包无测试文件；0 FAIL、0 SKIP）。命令/退出码/结果已保存至 `artifacts/dev-flow/requirement-plans/logs/review-cumulative-*`。

**计划自愈**：同步 GoDoc 轮 `TODO-IMP-005`/`TODO-CI-005` pending→completed（implementations 与 ci-tests 均 succeeded）；新增 review TODO `TODO-CI-006`（completed）；`invalidated_nodes=[]`。

**门禁**：五项全过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）。

**固定结果**已写入 `artifacts/dev-flow/requirement-plans/result.json`：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```