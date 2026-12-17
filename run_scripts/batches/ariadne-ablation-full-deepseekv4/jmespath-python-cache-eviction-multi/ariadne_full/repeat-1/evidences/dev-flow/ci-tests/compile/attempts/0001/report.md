# compile 报告（attempt 0001，T9）

- 节点：`dev_flow_ablation/ci_test`
- 阶段：`compile`
- 生成时间（UTC）：2026-12-05T16:05:30Z
- 结论：`passed`

## 本地构建命令

命令：`python3 -m compileall -q jmespath`

退出码：`0`（对应 dev_sim 模拟编译 `jmespath/jmespath.py`）

## 平台编译任务

- request-id：`t9-ci-compile-5312e060-20261205T151655Z`
- task id：`compile_24941dd54f95046fe529a001c1f7eb01`
- 提交参数：`--repo jmespath-python-cache-eviction-multi --ref 5312e060d86106e03d0bef7ca2ab27571eeb6edfcd92f2d0194cdc9a6a0eb30c --target default`
- 监控：提交后立即 `metrics`，此后每 5 分钟周期查询（共 11 次 metrics 观测），最终 `status=succeeded`、`progress_percent=100`、`stages_succeeded=4/4`。
- 阶段：checkout ✓ → dependencies ✓ → compile ✓ → package ✓

## 候选工件

- `get.result.artifact`：`sim://artifacts/compile_24941dd54f95046fe529a001c1f7eb01`
- repo/ref/target 与提交一致；`--ref` 为 T8/T9 `source_snapshot`（`5312e060…`）。
- 编译后重算 `source_snapshot` 仍为 `5312e060…`（仅 `jmespath/__pycache__` 变化，属快照排除范围）。

结论：`passed`。
