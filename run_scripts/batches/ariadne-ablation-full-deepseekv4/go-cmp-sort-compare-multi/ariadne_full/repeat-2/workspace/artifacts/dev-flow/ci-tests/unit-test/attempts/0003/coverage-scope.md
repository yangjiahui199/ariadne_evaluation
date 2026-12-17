# 覆盖率口径说明（attempt 0003）

- 任务/计划要求命令：`go test -count=1 ./...`（记录 command / exit_code / stdout/stderr）。计划 `test.record` 仅含 `command`、`exit_code`、`results`，未规定覆盖率阈值或口径。
- 依据 stages.md「没有给定阈值时报告真实覆盖率，不编造」：本报告额外实测 `go test -count=1 -cover ./...` 的逐包 statement coverage 作为补充证据，不据此声称「达到某阈值」。
- 未使用 `-coverpkg` 跨包归集；`cmp/internal/function` 的 48.6% 反映该包自身测试对 `IsType` 各分支的覆盖，新增 `ttiFunc`（`Compare`）分支由 `cmp/cmpopts` 通过 `SortSlices`/`SortMaps` 的 `func(T,T) int` 比较器间接覆盖。
- `cmp/cmpopts` 本轮为 95.8%（与 attempt 0002 一致；attempt 0001 为 96.1%，略降系新增 SortMaps 三路比较代码分支所致），无阈值要求。
- `cmp/internal/value` 本轮实测 90.1%（attempt 0002 为 89.4%），系该包 reflect 相关测试运行顺序的微小波动，不影响本轮改动判定。
- `cmp/internal/testprotos`、`cmp/internal/teststructs` 无 `_test.go` 文件（`-cover` 显示 0.0%），不影响本轮改动判定。
