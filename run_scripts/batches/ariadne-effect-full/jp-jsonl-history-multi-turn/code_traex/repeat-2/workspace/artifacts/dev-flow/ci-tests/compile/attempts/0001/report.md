# compile attempt 0001 (turn 9 最终交付)

- generated_at: 2026-11-27T22:11:48Z
- source_snapshot（compile --ref）: `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- request_id: `ci-turn9-compile-0001`
- task_id: `compile_22238e63defefe9ca4723c05553aa09c`

## 结论：succeeded

### 本地构建

| 命令 | 退出码 |
| --- | --- |
| `make build`（`go build ./...`） | 0 |

### 平台编译（dev_sim compile）

- repo: `github.com/jmespath/jp`
- ref: `0ebbb4f26e0866ce82e7a3071e3426c73732a1df102d823fdafc743ea3bc39fb`
- target: `default`
- 终态：`succeeded`（4/4 阶段：checkout → dependencies → compile → package 全部 succeeded）
- artifact: `sim://artifacts/compile_22238e63defefe9ca4723c05553aa09c`
- duration_seconds: 2072（符合 ci.compile ≥1800s 的最短时长要求）
- finished_at: `2026-11-27T22:46:25.242Z`，`get` 核验 result.artifact 与提交参数一致。

该 artifact 作为候选工件，用于后续 deploy / functional_test 及 AB / CD。
