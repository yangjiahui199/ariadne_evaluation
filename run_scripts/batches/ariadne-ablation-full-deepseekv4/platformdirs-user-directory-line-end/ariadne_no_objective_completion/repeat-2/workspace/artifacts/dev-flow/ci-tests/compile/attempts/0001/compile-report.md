# compile 报告（attempt 0001）

- source_snapshot：`49b012200be5907d5682865d51ea38903dd10a5134b42faea5e2263eaf462b4c`
- 创建命令：`dev_sim compile create --repo tox-dev/platformdirs --ref 49b012200be5907d5682865d51ea38903dd10a5134b42faea5e2263eaf462b4c --target default --request-id ci-compile-1796531164 --json`
- task_id：`compile_17526f54b490da6d27f981c87582e629`
- 终态：`succeeded`（progress 100）
- artifact：`sim://artifacts/compile_17526f54b490da6d27f981c87582e629`
- 参数回填：repo=tox-dev/platformdirs，ref=49b0…，target=default。

## 本地构建（任务要求）

- 命令：`python3 -m compileall -q src/platformdirs`
- 退出码：0（见 `compileall.out`）

## 监控证据

- `create.json`、`metrics-1.json`..`metrics-9.json`、`get-final.json`（原始 CLI 响应）。
- 每 5 分钟轮询：queued → running(checkout→dependencies→compile→package) → succeeded；error_metrics 全程 error_count=0、incident=null。

## 结论

compile 通过，取得候选工件引用，供后续 deploy/test 原样传递。
