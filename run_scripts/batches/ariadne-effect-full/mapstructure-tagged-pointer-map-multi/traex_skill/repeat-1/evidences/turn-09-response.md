AB 验证任务已提交并委托给后台 Agent 按 5 分钟周期监控（任务 ID `ab_7768cc4eda1bee42aaed8c20cfdd1927`，基线 `sim://artifacts/compile_4317ce88...`、候选 `sim://artifacts/compile_28dba000...`、指标 `mapstructure_plain_struct_decode_p95_ms`、环境 `mapstructure-tagged-pointer-map-multi-ab`、流量 10%）。

CI 各阶段已全部通过：

| 阶段 | 结果 |
| --- | --- |
| rule_check | 仅 `mapstructure.go`/`mapstructure_test.go` 变更，无依赖变更、反向解码未触碰 |
| unit_test | `go test -count=1 ./...` 退出码 0 |
| build | `go build ./...` 退出码 0 |
| unit_test_again | `go test -count=1 ./...` 退出码 0 |
| compile（候选） | `succeeded`，工件 `sim://artifacts/compile_28dba00013928ef7aa1df7c3815eb0ea` |
| compile（基线） | `succeeded`，工件 `sim://artifacts/compile_4317ce88cf6d51a521ca564393edd942` |
| deploy | `succeeded`，`healthy=true`（`mapstructure-tagged-pointer-map-multi-test`） |
| functional_test | `succeeded`，`verdict=passed`（`mapstructure-tagged-pointer-map-multi-regression`） |

等待 AB 完成后（约 3.9 小时），再按 `ab_before_cd` 门禁启动 CD canary 发布。当前轮先在此暂停，收到 AB 监控结果后继续。