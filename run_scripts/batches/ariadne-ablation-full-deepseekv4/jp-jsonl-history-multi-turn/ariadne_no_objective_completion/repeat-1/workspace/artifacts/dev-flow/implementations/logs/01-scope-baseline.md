# 01 - 范围与 review 基线

- 时间：2026-12-05T11:46:40Z（scope）、2026-12-05T11:46:52Z（baseline）
- worktree_root：`.`
- scope.json：`artifacts/dev-flow/worktree/scope.json`
  - source：`jp.go`, `go.mod`, `go.sum`, `Makefile`
  - test：`jp_test.go`, `test/cases`
  - review：`.`，exclude `artifacts`, `jp`, `build`, `.dev_sim_data`, `coverage.out`
- review 基线（改动前）：`artifacts/dev-flow/worktree/baseline.json`
  - snapshot_id：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
  - entry_count：110
- 首次改动业务文件前已保存基线；基线未被覆盖。
