# implement 实现记录（保护旧 less 与输入校验）

- recorded_at: 2026-11-27T16:15:03Z
- plan_ref: artifacts/dev-flow/requirement-plans/plan.json
- conclusion: succeeded（实现阶段完成，待 CI）
- implementation_action: updated

## 核验结论

现有实现已满足 REQ-10/11/12 保护，无需修改源码：

- bool less 路径语义与改动前一致：`sliceSorter.less`/`mapSorter.less` 在 `compare=false` 时仍读取 `.Bool()`；`sliceSorter.equal` 用 `!less(a,b) && !less(b,a)`，与改动前 `(less(a,b) || less(b,a))` 的否定等价；`checkSort` 的 bool 校验不变。
- 错误签名仍按原接口规则拒绝：`function.IsType` 已正确区分 `Less`（ttbFunc：两入参同类型且返回 bool）与 `Compare`（ttiFunc：两入参同类型且返回 int），并拒绝参数个数错误、返回类型非 bool/int、变参、两参数类型不一致（T≠U）；`SortSlices`/`SortMaps` 的 `(!compare && !function.IsType(vt, function.Less))` 保证其它签名 panic "invalid less function"。
- 类型化 nil 仍按原接口规则拒绝：`vf.IsNil()` 对 func(T,T) bool/int 及错误签名的类型化 nil 均 panic "invalid less function"。

## 变更范围

- cmp/cmpopts/util_test.go：`TestPanic` 补充 SortSlices/SortMaps 的以下用例（wantPanic "invalid less function"）：
  - `func(x, y int) int64`（返回类型非 bool/int）
  - `func(x int, y string) bool`（两参数类型不一致）
  - `func(x int, y int64) int`（两参数类型不一致）
  - `(func(int) int)(nil)`（错误签名类型化 nil）
  - 保留既有 `(func(_, _ int) bool)(nil)`、`(func(_, _ int) int)(nil)` 类型化 nil 用例。
- cmp/cmpopts/sort.go、cmp/internal/function/func.go：本轮无改动（核验通过）。

## 本地诊断（非全套 CI）

- `gofmt -l`：无输出（格式正确）。
- `go build ./...`：退出码 0。
- `go vet ./cmp/cmpopts ./cmp/internal/function`：退出码 0（含测试文件类型检查）。

按 Node 契约，`go test -count=1 ./...` 与完整 review 由后续 ci_test 阶段负责，本节点不执行。

## 快照

- baseline（review，改动前，沿用不覆盖）：1ea22be8a7f342f76cdcbfc404d7e5b4c134f170380b1d2bd068c991aa66c8f0
- source（改动后，未变）：8fa1f03085c73c19a0ec2bfadcd9d43eb80167a3a3872bfc60c4d778f81ba3db
- test（改动后）：f45aabf68d041e08a56716f56f1f4cbd0c8acef476c6c0b7778a0992718ad114
- review（改动后）：826f5a198275d2cc6b59aa3b0f93893d25aacaeb50ac98ac3fb14f59cfd70ca6
