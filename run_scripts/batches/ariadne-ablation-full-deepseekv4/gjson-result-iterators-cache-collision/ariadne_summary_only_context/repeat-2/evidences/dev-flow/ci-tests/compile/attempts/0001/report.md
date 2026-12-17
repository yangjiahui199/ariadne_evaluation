# compile 报告（attempts/0001）

- 结论：passed
- repo：`tidwall/gjson`
- ref（source_snapshot）：`8e40d2d280844891cdc8826ad1826d712e21012ddab51c303bcf0d60dd22bf92`
- target：`default`
- task_id：`compile_f17f1b59c71521948b21a5efed5dadec`
- request_id：`ci-compile-tidwall-gjson-8e40d2d2`
- 终态：`succeeded`（progress 100，4/4 stages succeeded，finished_at 2026-12-05T08:13:18.472Z）
- artifact：`sim://artifacts/compile_f17f1b59c71521948b21a5efed5dadec`
- 参数与产物绑定：get.result.repo/ref/target 与提交一致，ref 等于当前 source_snapshot。

本地构建（local_build_required=true，任务要求本地 `go build ./...` 成功）：

- 命令：`go build ./...`
- 退出码：0
- 原始输出：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/go-build-all.out`（空输出=成功）

平台原始响应：

- `artifacts/dev-flow/ci-tests/compile/attempts/0001/create.json`
- `artifacts/dev-flow/ci-tests/compile/attempts/0001/get.json`
