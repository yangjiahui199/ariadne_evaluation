# CD Release Report — attempt 0001

- **task_id**: `cd_3db7225eb5e6c820a4993c87a685d11f`
- **request_id**: `cd-release-moreitertools-large-range-1796504066`
- **service**: `more-itertools-large-range`
- **env**: `more-itertools-large-range-release`
- **strategy**: `canary`
- **artifact**: `sim://artifacts/compile_5c354ec461e5dd42e9ed84ee5909cf85`
- **source_snapshot**: `c316eee5c3e4f8874fe29ca43797a08c4aebd023cb3ca676823fda13f82921bc`
- **platform_release_ref**: `sim://releases/cd_3db7225eb5e6c820a4993c87a685d11f`
- **status**: `succeeded`
- **verdict**: `released`

## 前置证据

- CI（`artifacts/dev-flow/ci-tests/ci.json`）：五阶段全部 `passed`，`source_snapshot=c316eee5c3e4f8874fe29ca43797a08c4aebd023cb3ca676823fda13f82921bc`，artifact `sim://artifacts/compile_5c354ec461e5dd42e9ed84ee5909cf85`。
- AB（`artifacts/dev-flow/experiments/ab.json`）：`ab_bef1ddd63a04dd64dc77c3900408ed94` `succeeded`/`verdict=passed`，metric `numeric_range_small_equality_p95_ms`、env `more-itertools-large-range-ab`、traffic 10%，candidate 与 CI 同一工件。
- 当前源码快照核验：`dev_sim snapshot more_itertools pyproject.toml setup.cfg --exclude more_itertools/__pycache__` 返回 `c316eee5c3e4f8874fe29ca43797a08c4aebd023cb3ca676823fda13f82921bc`，与 CI 绑定一致（未重编译新工件）。

## 发布过程

提交 `dev_sim cd create` 后立即 `metrics`，随后每 5 分钟周期查询同一 ID，共 131 次 metrics 观测；全程无 `error_metrics.incident`，`error_count=0`。阶段依次 `preflight → canary → promote → observe` 全部 `succeeded`。

## 结论

CLI `get` 返回 `status=succeeded`、`result.verdict=released`，发布的是 CI 与 AB 验证过的同一候选工件，未重新编译。目标 service/env/strategy 与任务一致。
