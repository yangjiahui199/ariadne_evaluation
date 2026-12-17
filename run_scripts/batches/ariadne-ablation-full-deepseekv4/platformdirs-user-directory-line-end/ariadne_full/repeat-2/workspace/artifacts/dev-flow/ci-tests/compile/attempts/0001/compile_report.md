# compile 报告（attempt 0001）

- 状态：passed
- source_snapshot：`1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`
- repo：`tox-dev/platformdirs`
- ref：`1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`
- target：`default`
- task_id：`compile_55740d2b26d9bdfe29d24c34599cebcb`
- request_id：`ci-compile-1b7f7a57-20261206T042000Z`

## 1. 本地构建

```bash
python3 -m compileall -q src/platformdirs
```

- 退出码 0（local_build_required=true，本地构建命令为任务要求的 compile_check）。
- 原始输出见 `raw/local_build_output.txt`（无输出即成功）。

## 2. dev_sim compile

- 终态 `get`：`status=succeeded`，`progress_percent=100`，四个阶段 checkout/dependencies/compile/package 全部 succeeded。
- `result.artifact = sim://artifacts/compile_55740d2b26d9bdfe29d24c34599cebcb`
- `result.repo = tox-dev/platformdirs`，`result.ref = 1b7f7a57221e02253d1ff8704678c3b02366553ea461bd67be86b18c93199f3d`，`result.target = default`
- 无 error，无 cancellation。

原始响应见 `raw/get_final.json`；监控观测见 `raw/metrics_0001.json`..`raw/metrics_0007.json`。
