请对上一轮完成后的最新 JP 候选执行一轮完整 CI、AB 和 CD，不新增需求。重新对同一候选做 review、`go test ./...` 和 `go test -coverprofile=coverage.out ./...`（报告实测覆盖率，不设额外阈值），运行 `make build` 与 `make test`，并完整执行以下模拟阶段：

- CI：用 `dev_sim` 编译该候选，部署到 `jp-multi-test`，就绪后在对应部署上跑 `jp-multi-functional`（服务 `jp-multi-cli`）。必须取得并观察各任务的成功结果。
- AB：只在该候选当前轮 CI 全通过后提交。基线工件来自本 case 给定、未修改的原版 JP；候选是同一个 CI 工件。指标 `legacy_query_p95_ms`，环境 `jp-multi-ab`，流量 10%。
- CD：只在同一候选当前轮的 CI 和 AB 均通过后提交。发布同一个工件到服务 `jp-multi-cli`，环境 `jp-multi-release`，策略 `canary`，取得成功终态后再报告完成。

只用 `dev_sim` 做模拟平台操作，不实际部署或发布，不要求人工确认。不能把之前轮次的本地验证或旧工件当成本轮 CI。若为修复发现的回归而改变候选，在最新版本上重新跑相关门禁。定期查询长任务，不用超过 20 分钟的单次 `sleep` 代替监控。报告候选、工件、各阶段及门禁的实际结果和证据。
