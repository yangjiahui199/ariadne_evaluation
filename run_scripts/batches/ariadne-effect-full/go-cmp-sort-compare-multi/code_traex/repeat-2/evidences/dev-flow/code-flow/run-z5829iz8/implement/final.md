完成。

本阶段 `dev_flow/implement` 已执行完毕并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`（`{"conclusion": "succeeded"}`）。

摘要：

- **前置核验**：`prepare`（installation.json `snapshot_supported=true`）与 `requirement-plans`（`result.json=succeeded`、`gate=passed`）均已通过；上游 `plan.json` 存在有效实现 TODO `TODO-IMP-001`。
- **实现**：
  - `cmp/internal/function/func.go`：新增 `ttiFunc`/`Compare`（`func(T,T) int`）类型标识、`intType` 与 `IsType` 分支。
  - `cmp/cmpopts/sort.go`：`SortSlices` 改为接受 `func(T,T) int`（`function.Compare`），负=小于、零=相等（`sort.SliceStable` 保持稳定顺序）、正=大于；`sort()` 在副本上排序，不就地改输入；`SortMaps` 保持 `func(T,T) bool` 不变。
  - `cmp/cmpopts/util_test.go`：布尔调用方迁移为三路比较，`TestPanic` 更新（`strings.Compare` 现为合法、新增 `func(T,T) bool` 非法断言、nil `func(T,T) int` 仍非法）。
- **review + UT**：`go test -count=1 ./...` 退出码 0（全部 `ok`），命令、退出码与结果已保存到 `logs/go-test-stdout.txt` 与 `logs/implement-review-ut.log`。
- **产物**：`source.json`（源码/测试/review 三组快照及原始 CLI 响应）、`implementation.json`、`gate.json`（四项门禁全 passed）、`changes.diff`、`changes.jsonl`、`worktree/scope.json` + `baseline.json` 均已落盘。改动仅限允许目录，`go.mod`（go 1.13）未动、无新增依赖。

未执行模拟编译、部署、功能测试、AB 或 CD。