# AB 实验报告

- 任务 ID：`ab_c39dbdd51426c9f2e7c2b66b46adb6df`
- request-id：`ab-validate-20261205T124322Z`
- 状态：`succeeded`（终态）
- 结论：`verdict=passed`
- 实验报告：`sim://experiments/ab_c39dbdd51426c9f2e7c2b66b46adb6df`

## 实验参数

| 项 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_e922358fd0317e985aa260e3eea9b9ab`（未修改源码独立编译工件） |
| candidate | `sim://artifacts/compile_24b45f7af817df265766473c79ac9d80`（通过 CI 的工件，未重新编译） |
| metric | `naturaltime_short_delta_p95_ms` |
| env | `humanize-distant-time-ab` |
| traffic_percent | 10 |

## 基线来源

- 未修改源码：git HEAD `49fa490c`（master）
- review 范围基线快照：`b632fb9826d85734cb9873321fecb5a15f9ff56dc0a485a25138b4703a14c271`（与 `artifacts/dev-flow/worktree/baseline.json` 记录一致）
- 未修改源码快照（src scope）：`c6c168aba21fd44f2dae5b36c45e05d19ca89e5f95d1ffc9f219ed9759293eed`
- 基线编译任务：`compile_e922358fd0317e985aa260e3eea9b9ab`（repo=python-humanize/humanize, target=default），succeeded

## 候选来源

- CI 编译任务：`compile_24b45f7af817df265766473c79ac9d80`，succeeded
- 候选源码快照：`170131d3a5e3d53137f091e1a6811c6ed24c39d64f4d4867eb883378e4577881`
- 与当前工作区重新计算的 source_snapshot 一致，CI 仍有效

## 阶段

| 阶段 | 状态 |
| --- | --- |
| validate | succeeded |
| warmup | succeeded |
| observe | succeeded |
| analyze | succeeded |

## 门禁

见 `artifacts/dev-flow/experiments/gate.json`。九项检查全部 passed（ci_current、variants_valid、environment_valid、experiment_passed、metric_contract、provenance、prepare_passed、requirement_plan_current、implementation_current）。
