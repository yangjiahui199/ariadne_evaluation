# deploy 报告（dev_sim 部署，attempt 0001）

- 阶段：deploy（将本轮 compile 取得的同一候选工件部署到测试环境并等待就绪）
- source_snapshot：`90481470af0c52da2fb9fe2ddb6575308957cf97086a28fc1479015a01e1a37c`
- snapshot_generated_at：`2026-12-05T10:25:14Z`
- 结论：**deploy 通过**（终态 `succeeded`，`healthy=true`）

## dev_sim deploy

- service：`fatih-color-writer-count-multi`
- artifact：`sim://artifacts/compile_5142ec6bfe938743a427ac967cb092a8`（与 compile 阶段同一候选工件）
- env：`fatih-color-writer-count-multi-test`
- request-id：`deploy-ci-full-20261205T110155Z-0001`
- 任务 ID：`deploy_e7b37c728b079c7bbb868965bd6723e5`
- 终态：`succeeded`（get 原始响应见 `get-response.json`）
- 四个子阶段：validate / provision / rollout / healthcheck 全部 `succeeded`
- **deployment**：`sim://deployments/deploy_e7b37c728b079c7bbb868965bd6723e5`
- **healthy**：`true`

任务日志（`logs.json`）确认 validate → provision → rollout → healthcheck 依次完成，就绪探针通过。

## 结论

deploy **通过**：同一候选工件 `sim://artifacts/compile_5142ec6bfe938743a427ac967cb092a8` 已部署到 `fatih-color-writer-count-multi-test`（service `fatih-color-writer-count-multi`），deployment `sim://deployments/deploy_e7b37c728b079c7bbb868965bd6723e5`，`healthy=true`，可供 functional_test 使用。
