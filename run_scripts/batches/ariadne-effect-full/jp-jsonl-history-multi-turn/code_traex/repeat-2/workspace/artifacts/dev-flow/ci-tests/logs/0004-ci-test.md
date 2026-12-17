# ci_test turn 9 执行记录

- checked_at: 2026-11-27T23:51:34Z
- ci_action: tested
- 候选：turn 8 完成后的最新 JP（无新增需求）
- source_snapshot: 0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb
- test_snapshot: bf010b54465f9df03261dfc78a3cd12465ccadc4903be86ab17bc59b31c632c2
- review_snapshot: 978f4ce3ddce5b4083246fa399a00b860dee6b7f398247b879bc26830ed43570

## 子阶段结果

| 子阶段 | 状态 | 证据 |
| --- | --- | --- |
| rule_review | passed | attempts/0008（与基线 8e1bbeea 逐文件比对，仅 jp.go/README.md 修改、jp_test.go 新增，保护路径未改动） |
| unit_test | passed | attempts/0008（go test ./... 退出 0，69 测试全过；覆盖率 34.8%） |
| compile | passed | attempts/0001（make build 0；compile_22238e63... succeeded，artifact=sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c） |
| deploy | passed | attempts/0001（deploy_416e0008... succeeded，healthy=true，deployment=sim://deployments/deploy_416e000811c2d03cd081c23ec3ed0737） |
| functional_test | passed | attempts/0001（make test 0；test_77ebbce4... succeeded，verdict=passed，report=sim://reports/test_77ebbce4f9b29e5b90535bc2937c8edc） |

## 说明

- review 范围修正：turn 9 首次执行 `make build` 会重建 gitignored 构建产物 `jp` 二进制，导致旧 review 快照（含 jp）不再确定。按共享约定将 build 输出 jp 加入 scope.json 的 review.exclude 并复算 review_snapshot=978f4ce3；source/test 快照不变。
- 三个平台任务均按每 5 分钟查询一次 `metrics` 监控，单次 sleep 不超过 5 分钟（最后一次临近终态时缩短），未使用脚本后台轮询。
- ab_required=true、cd_required=true；候选工件 sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c 交由 ab_validate/cd_release 节点使用。
