# AB 对照实验 — fatih/color（Fprint/Fprintf 字节计数修复）

## 任务

对已通过完整 CI 的当前候选执行 AB 对照实验：baseline 取原始源码单独工件，metric=`color_existing_sprint_p95_ms`，env=`fatih-color-writer-count-multi-ab`，流量 10%。只经 dev_sim 模拟平台提交并周期查询，不用单次超过 20 分钟的 sleep 代替监控。

## 变体与版本绑定

| 项 | 值 |
| --- | --- |
| baseline artifact | `sim://artifacts/compile_868540a4b845f2d4f36860245a33dac0`（原始源码快照 `adbe7380...`，git HEAD fb91f3d） |
| candidate artifact | `sim://artifacts/compile_ba63f591a88ba9e7055180c8c946137f`（当前 CI 源码快照 `01e1836c...`） |
| source_snapshot | `01e1836c8829a789938564de27ac8a3090b4e7d899103fa91896e73880b53663` |
| snapshot_generated_at | `2026-12-05T09:39:17Z` |
| metric / env / traffic | `color_existing_sprint_p95_ms` / `fatih-color-writer-count-multi-ab` / `10` |

baseline 与 candidate 不同：源码 ref（`adbe7380...` vs `01e1836c...`）与 artifact 均不同。基线构建独立记录于 `baseline-build/`，未覆盖候选 CI。

## 实验执行

- 基线构建：`dev_sim compile create --repo fatih/color --ref adbe7380... --target default`
  - task id：`compile_868540a4b845f2d4f36860245a33dac0`，request-id：`ab-baseline-compile-fatih-color-20261205T113916Z`
  - 终态 `succeeded`，artifact `sim://artifacts/compile_868540a4b845f2d4f36860245a33dac0`
- AB 提交：`dev_sim ab create --baseline <baseline> --candidate <candidate> --metric color_existing_sprint_p95_ms --env fatih-color-writer-count-multi-ab --traffic-percent 10`
  - task id：`ab_42c0332913aa59cc88153361c3c3df7a`，request-id：`ab-fatih-color-20261205T122037Z`
- 阶段：`validate → warmup → observe → analyze` 全部 `succeeded`
- 终态：`succeeded`，`result.verdict=passed`，report `sim://experiments/ab_42c0332913aa59cc88153361c3c3df7a`

## 监控与证据

- 每 5 分钟由 Agent 单次 `metrics` 查询并分析，全程无 incident、无 error、无自愈重试。
- 基线构建监控：`baseline-build/monitor.jsonl`；AB 监控：`attempts/0001/monitor.jsonl`（26 轮），日志 `attempts/0001/logs.json`，`next_after=15`、`has_more=false`。

## 结论

六项 AB 门禁（ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance）与三项前置（prepare / requirement_plan / implement）全部通过，`ab_required=true`，`ab_action=tested`，输出 `succeeded`。
