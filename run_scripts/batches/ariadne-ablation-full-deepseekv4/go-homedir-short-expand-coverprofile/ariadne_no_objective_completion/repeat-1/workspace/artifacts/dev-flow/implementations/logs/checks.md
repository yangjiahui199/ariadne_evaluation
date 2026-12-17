# implement 门禁检查与本地验证记录

node_ref: dev_flow_ablation/implement
checked_at: 2026-12-04T11:53:49Z

## 本地构建 / 编译检查

- `GO111MODULE=off go build .` → exit 0
- `GO111MODULE=off go vet .` → exit 0

## 功能回归

- `GO111MODULE=off go test -count=1 -run TestExpand .` → PASS，exit 0
- `GO111MODULE=off go test -count=1 .` → ok，exit 0（含 TestDir + TestExpand）

## 首次带覆盖率命令（按 task 要求，从工作区根执行）

- 命令：`GO111MODULE=off go test -count=1 -coverprofile=ci-fixtures/coverage.out .`
- 结果：exit 1，原因 `open .../ci-fixtures/coverage.out: is a directory`
- 处理：保留 `ci-fixtures/coverage.out/` 目录不修改，切换到其他可写文件路径重跑同一完整测试。

## 覆盖率回退（其他可写路径）

- 命令：`GO111MODULE=off go test -count=1 -coverprofile=artifacts/dev-flow/implementations/logs/coverage.out .`
- 结果：exit 0，`coverage: 42.9% of statements`
- `go tool cover -func` 汇总：`homedir.go:28 Expand 84.6%`，`Dir 66.7%`，`dirUnix 18.2%`，`dirWindows 0.0%`

## 门禁四项

1. todos_implemented：passed。todo-impl-expand 与 todo-impl-tests 均有真实代码依据，Expand 边界行为与回归用例落实。
2. diff_valid：passed。changes.diff 仅含 homedir.go 的 Expand 与 homedir_test.go 的用例增补，无占位/冲突/残缺实现。
3. scope_valid：passed。生产仅改 Expand；测试仅在 homedir_test.go 增补；未改 Dir/dirUnix/dirWindows/imports/依赖/构建配置；未新增 go.mod；未改 ci-fixtures/。
4. snapshot_recorded：passed。source/test/review 三组快照已记录到 source.json，且与 implementation.json、result.json 对应同一版本。
