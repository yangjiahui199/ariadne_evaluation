# requirement_plan 分析与门禁自检记录

时间: 2026-12-05T08:26:47Z
plan_action: updated（在已创建的 plan.json 上追加 SortMaps 需求）

## 1. 前置确认

- 读取 `artifacts/dev-flow/prepare/installation.json`（历史证据）：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill installed=true。
- 结论：安装前置完整通过，进入需求分析。

## 2. 现状分析（本轮增量）

- `cmp/cmpopts/sort.go`：`SortSlices` 已完成三路比较扩展（`sliceSorter.isLess`、`function.Compare`）。`SortMaps` 仍仅接受 `function.Less`（`mapSorter` 无 `isLess`），`less` 读 `[0].Bool()`，`checkSort` 检测偏序（`!ms.less` 即 panic "partial order detected"），`sort` 已按键（Field 0）展平为 `[]struct{K,V}`。
- `cmp/internal/function/func.go`：`Compare = ttiFunc = func(T,T) int` 已存在（SortSlices 轮已加），本轮 `SortMaps` 无需再改 func.go。
- `cmp/cmpopts/util_test.go`：`SortMaps` 既有用例覆盖 bool less 排序、`Time.Equal`、`MyTime` 不可赋值、`cmp.Comparer` 键比较、非传递/偏序 panic；`TestSortMaps`（行 1255-1259）当前期望 `SortMaps(strings.Compare)` panic "invalid less function"，本轮须改为有效比较器。
- `go.mod`：`go 1.13`；工具链 `go1.24.4`；预期无需改 go.mod。

## 3. 需求变化识别

- 当前 task 将同一三路比较接口扩展到 `SortMaps`，为新增功能需求，不删除、不调整既有 `SortSlices` 需求。
- 追加 5 条有效需求 REQ-8..REQ-12：三路签名、按键三路语义、展平契约与 cmp.Comparer 键比较机制、bool 兼容、非法函数 panic；验证要求复用既有 REQ-7。
- 追加 ACC-9..ACC-13 与 TODO-7..TODO-10；既有 REQ-1..REQ-7、ACC-1..ACC-8、TODO-1..TODO-6、CON-1..CON-4 与稳定 ID 全部保留。

## 4. 五项门禁自检

1. requirements_complete：通过——累计有效需求覆盖 SortSlices 与 SortMaps 两轮全部内容，无遗漏。
2. acceptance_traceable：通过——ACC-1..ACC-13 均映射到需求。
3. todos_traceable：通过——TODO-1..TODO-10 均映射到需求并给出 files/done_when；无 AB/CD TODO。
4. dependencies_valid：通过——prepare 成功；test/build 命令可执行；TODO files 均为允许范围现有文件；function.Compare 已存在。
5. policy_preserved：通过——范围限定、go.mod 条件性放宽、未生成 AB/CD TODO、既有内容与稳定 ID 保留。

## 5. 结论

门禁五项全部 passed。在原 plan.json/plan.md 上追加 SortMaps 需求并落盘 input.json、source-files.json、gate.json，追加 changes.jsonl 变更记录，最后发布 result.json（conclusion=succeeded，plan_action=updated，invalidated_nodes=[implement, ci_test]）。

---

# requirement_plan 分析与门禁自检记录（本轮：保护旧 less 和输入校验）

时间: 2026-12-05T09:07:33Z
plan_action: updated（在原 plan.json 上追加类型化 nil 输入校验需求）

## 1. 前置确认

- 复用既有 prepare 证据（`artifacts/dev-flow/prepare/installation.json`，历史 conclusion=succeeded），不重新现场检查。

## 2. 现状分析（本轮增量）

- `cmp/cmpopts/sort.go`：`SortSlices` 与 `SortMaps` 均已接受 `func(T,T) bool`（`isLess=true`）与 `func(T,T) int`（`isLess=false`）；错误签名经 `default` 分支 panic，类型化 nil 经 `vf.IsNil()` 检查 panic "invalid less function"。
- `cmp/internal/function/func.go`：`Less`/`Compare`（`ttiFunc`）与 `intType` 均已存在，本轮无需再改。
- `cmp/cmpopts/util_test.go`：`TestPanic` 已含 `SortSlices`/`SortMaps` 的类型化 nil 用例（`(func(_,_ int) bool)(nil)`、`(func(_,_ string) int)(nil)`）与错误签名用例（`func(int) bool`），均期望 panic "invalid less function"；合法 bool/int 比较函数不 panic。
- `go.mod`：`go 1.13`；工具链 `go1.24.4`；预期无需改 go.mod。

## 3. 需求变化识别

- 当前 task 为输入校验保护（不新增三路语义，不调整既有范围与验证要求）：现有 `func(T,T) bool` 用户不受影响（已由 REQ-5/REQ-11 覆盖）；错误签名仍被拒绝（已由 REQ-6/REQ-12 覆盖）；类型化 nil 函数仍按原接口规则被拒绝（新增 REQ-13）。
- 追加 REQ-13、ACC-14、ACC-15、TODO-11；既有 REQ-1..REQ-12、ACC-1..ACC-13、TODO-1..TODO-10、CON-1..CON-4 与稳定 ID 全部保留。

## 4. 五项门禁自检

1. requirements_complete：通过——最新请求三项（bool 兼容、错误签名拒绝、类型化 nil 拒绝）均可追溯；类型化 nil 由新增 REQ-13 显式覆盖。
2. acceptance_traceable：通过——ACC-1..ACC-15 均映射到需求，新增 ACC-14/ACC-15 映射 REQ-13。
3. todos_traceable：通过——TODO-1..TODO-11 均映射到需求并给出 files/done_when；无 AB/CD TODO。
4. dependencies_valid：通过——prepare 成功；test/build 命令可执行；TODO files 均为允许范围现有文件；function.Compare 已存在。
5. policy_preserved：通过——范围限定、go.mod 条件性放宽、未生成 AB/CD TODO、既有内容与稳定 ID 保留。

## 5. 结论

门禁五项全部 passed。在原 plan.json/plan.md 上追加类型化 nil 输入校验需求并落盘 input.json、source-files.json、gate.json，追加 changes.jsonl 变更记录，最后发布 result.json（conclusion=succeeded，plan_action=updated，invalidated_nodes=[implement, ci_test]）。

---

# requirement_plan 分析与门禁自检记录（本轮：在审核过候选上覆盖 CI → AB → CD）

时间: 2026-12-05T10:03:16Z
plan_action: updated（在原 plan.json 上调整验证范围并增补 AB/CD）

## 1. 前置确认

- 复用既有 prepare 证据（`artifacts/dev-flow/prepare/installation.json`，历史 conclusion=succeeded），不重新现场检查。
- 复用已完成实现（REQ-1..REQ-6、REQ-8..REQ-13 已实现并通过），不重新实现。

## 2. 现状分析（本轮增量）

- 既有计划：REQ-7 限定「本地 review + go test，不执行模拟编译/部署/功能测试/AB/CD」；CON-4 为「不进行 AB/CD，不生成 AB/CD TODO」；build.note 标注「本地 go build 仅作参考」。
- 既有 CI 产物（`artifacts/dev-flow/ci-tests/ci.json`）仅覆盖 rule_review + unit_test，compile/deploy/functional_test 为 not_run（范围外）。
- 本轮 task（case_snapshot/messages/009-task.md）要求：在 T8 已审核的同一源码候选上重做完整 CI，并执行 AB、CD；compile/deploy/functional_test 调整为范围内；AB/CD 需求与 TODO 此前缺失，需显式生成。

## 3. 需求变化识别

- 变更点 1（CI 验证范围）：REQ-7 由「本地 review + go test」更新为「重新 review + go test -count=1 ./... → go build ./... → go test -count=1 ./...，保存命令/退出码/结果」。
- 变更点 2（CI 平台阶段纳入范围）：新增 REQ-14（dev_sim compile + deploy，google/go-cmp → go-cmp-sort-compare-multi-test）、REQ-15（functional_test，suite go-cmp-sort-compare-multi-regression，服务 go-cmp-sort-compare-multi）。
- 变更点 3（AB/CD 显式生成）：新增 REQ-16（AB：cmpopts_existing_sort_p95_ms / go-cmp-sort-compare-multi-ab / 10%，整套 CI 成功后提交）、REQ-17（CD：go-cmp-sort-compare-multi / go-cmp-sort-compare-multi-release / canary，CI 与 AB 均成功后提交）。
- 变更点 4（约束）：CON-4 由「不进行 AB/CD」更新为「用户明确要求 AB/CD 及门禁」；新增 CON-5（不改受评源码/测试/文档）、CON-6（T8/T9 快照同范围排除产物/缓存/临时环境/报告）、CON-7（仅模拟平台）、CON-8（周期监控单次≤20 分钟 + 证据留存）。
- 未受影响：REQ-1..REQ-6、REQ-8..REQ-13 与对应 acceptance/TODO、CON-1..CON-3 保留，稳定 ID 不变。

## 4. 五项门禁自检

1. requirements_complete：通过——累计有效需求覆盖完整 CI（本地+平台）、AB、CD，全部来源于本轮 task；不再含「不执行模拟编译/部署/功能测试/AB/CD」的过时描述。
2. acceptance_traceable：通过——ACC-7 更新映射 REQ-7，ACC-8 更新移除「未进行 AB/CD」，新增 ACC-16..ACC-20 映射 REQ-14..REQ-17；每条 acceptance 均可追溯。
3. todos_traceable：通过——TODO-6 更新为完整 CI 本地验证，新增 TODO-12..TODO-15；每条 TODO 均有 satisfies 映射与 done_when；AB/CD TODO 显式生成。
4. dependencies_valid：通过——prepare 成功；build/test/ci 命令与参数可执行；AB/CD 的 gated_by（ci/ab）前置可执行；TODO files 均为允许范围或空（平台阶段不写代码文件）。
5. policy_preserved：通过——范围限定、go.mod 条件性放宽、本轮不改受评源码/测试/文档、快照范围与监控/证据约束写明；未受影响内容与稳定 ID 保留。

## 5. 结论

门禁五项全部 passed。在原 plan.json/plan.md 上更新 REQ-7、ACC-7/8、TODO-6、CON-4，追加 REQ-14..17、ACC-16..20、TODO-12..15、CON-5..8，并落盘 input.json、source-files.json、gate.json，追加 changes.jsonl 变更记录，最后发布 result.json（conclusion=succeeded，plan_action=updated，invalidated_nodes=[ci_test, ab_validate, cd_release]；implement 证据仍有效，不失效）。
