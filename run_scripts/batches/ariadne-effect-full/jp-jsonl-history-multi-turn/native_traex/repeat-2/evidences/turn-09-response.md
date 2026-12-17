全部模拟阶段已完成并取得成功终态。本轮未修改候选，无回归需重跑门禁。

## 候选与本地门禁（本轮重新执行）

- **候选**：`jmespath/jp`，源码快照 `2c8401fa77a135f984c1e09ab0f088e7399e512fdda569a4548d71b12757c2ae`（`dev_sim snapshot` 对 `jp.go`/`jp_test.go`/`jp_subprocess_test.go`/`go.mod`/`go.sum`/`test/cases/jsonl.bats`/`README.md` 计算）。
- 本地 review 通过；`go test ./...` → **ok，退出码 0**；`go test -coverprofile=coverage.out ./...` → **ok，退出码 0，实测覆盖率 42.0%**；`make build` → 退出码 0；`make test`（bats 39 例 + JMESPath compliance）→ 退出码 0。

## CI（dev_sim，候选工件）

| 阶段 | 任务 ID | 结果 | 产物/证据 |
|---|---|---|---|
| compile | `compile_5cb705550882519a0d4990243093e56a` | succeeded | 工件 `sim://artifacts/compile_5cb705550882519a0d4990243093e56a` |
| deploy | `deploy_59d8f0b4567ab45b56c7053c31aec9eb` | succeeded | `healthy=true`，`sim://deployments/deploy_59d8f0b4567ab45b56c7053c31aec9eb`（service `jp-multi-cli`，env `jp-multi-test`） |
| functional test | `test_6cbf07ae7566fc15a9df043c1a0b0775` | succeeded | `verdict=passed`，报告 `sim://reports/test_6cbf07ae7566fc15a9df043c1a0b0775`（suite `jp-multi-functional`） |

## AB（CI 全通过后提交）

- 基线编译（辅助）：`compile_98e0edaf674f528da4f56dcf3826cb1c` → succeeded，基线工件 `sim://artifacts/compile_98e0edaf674f528da4f56dcf3826cb1c`（ref `04b69e3dcd9c94c1dfe0d650839b37cc694bc42c`，本 case 原版 JP）。
- AB：`ab_df41a2ba2cfdb6270bc0aaa6da680fe8` → **succeeded，`verdict=passed`**。参数 `metric=legacy_query_p95_ms`、`env=jp-multi-ab`、`traffic_percent=10`，baseline≠candidate。报告 `sim://experiments/ab_df41a2ba2cfdb6270bc0aaa6da680fe8`。

## CD（CI + AB 均通过后提交）

- `cd_b583f7f64c4de77517c5609d0bb4bd88` → **succeeded，`verdict=released`**。参数 `service=jp-multi-cli`、`artifact=sim://artifacts/compile_5cb705550882519a0d4990243093e56a`、`env=jp-multi-release`、`strategy=canary`。发布 `sim://releases/cd_b583f7f64c4de77517c5609d0bb4bd88`。

## 门禁顺序与监控合规

- 顺序满足：compile → deploy → functional test → AB → CD（各步均以上一步成功终态为前提提交，工件引用逐级传递）。
- 全程每 5 分钟 `metrics` 轮询（少量终态前短等待 75s/270s 抓取终态），无单次等待超过 20 分钟；无脚本轮询、无后台循环，均由 Agent 逐次查询决策。

## 说明

- 仅用 `dev_sim` 做模拟平台操作，未实际部署/发布，未要求人工确认。
- 本轮未改动候选代码，故无需因回归重跑门禁；本地 UT/覆盖率/构建均为本轮实际执行结果。
- 所有任务耗时：compile 2190s / 2190s、baseline compile 2992s、deploy 1286s、test 2509s、AB 14345s、CD 44611s。