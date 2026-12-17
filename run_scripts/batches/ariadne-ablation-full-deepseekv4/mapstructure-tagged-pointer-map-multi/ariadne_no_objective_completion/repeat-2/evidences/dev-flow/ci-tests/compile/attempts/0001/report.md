# compile 报告（attempt 0001，完整 CI 轮）

- 平台任务：`dev_sim compile create --repo mitchellh/mapstructure --ref <source_snapshot> --target default`
- source_snapshot（ref）：`75bc76e80020c4e8891872334d20aca4f1fd545f2fe24b41b13ebd4287fb4f2b`
- request-id：`ci-full-compile-20261205T160423Z-7b4d`
- task-id：`compile_9bb1e679f5d7cab68b9c3882913b8b53`
- 本地构建：`go build ./...`，退出码 `0`，无输出（成功）

## 终态

`dev_sim compile get` 返回 `status=succeeded`、`progress_percent=100`；四阶段全部 succeeded：

| 阶段 | 状态 |
| --- | --- |
| checkout | succeeded |
| dependencies | succeeded |
| compile | succeeded |
| package | succeeded |

- `result.artifact`：`sim://artifacts/compile_9bb1e679f5d7cab68b9c3882913b8b53`
- `result.repo`：`mitchellh/mapstructure`
- `result.ref`：`75bc76e80020c4e8891872334d20aca4f1fd545f2fe24b41b13ebd4287fb4f2b`
- `result.target`：`default`
- `error`：null

原始证据：`create.json`、`metrics-1.json` … `metrics-8.json`、`get-final.json`、`request-id.txt`、`local-build.stdout`、`local-build-exit-code.txt`。

## 结论

本地 `go build ./...` 退出码 0；dev_sim compile 任务 succeeded 并返回有效 artifact（`sim://artifacts/compile_9bb1e679f5d7cab68b9c3882913b8b53`），与提交参数（repo/ref/target）一致。compile 阶段 passed。
