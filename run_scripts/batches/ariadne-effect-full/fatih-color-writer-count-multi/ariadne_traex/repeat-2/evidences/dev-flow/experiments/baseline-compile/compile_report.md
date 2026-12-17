# AB 基线工件构建报告

## 结论
- 状态：succeeded
- 基线源码快照（原始基线）：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- 基线工件：`sim://artifacts/compile_d0456e88cb5bb2cc584d2ac50b47dbe1`
- task_id：`compile_d0456e88cb5bb2cc584d2ac50b47dbe1`
- request_id：`final-ab-baseline-compile-97212fd6`

## 命令与参数
```bash
dev_sim compile create --repo fatih/color \
  --ref 97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba \
  --request-id final-ab-baseline-compile-97212fd6 --json
```

## 观测
- 提交后立即 `dev_sim compile metrics`（metrics_0001，queued，error_count=0）。
- 按 5 分钟周期查询原 task ID（单次 sleep ≤20 分钟），metrics_0001..0010 全程 `error_count=0`、`failed_stage_count=0`、`incident=null`。
- 终态 `dev_sim compile get`：status=succeeded、四阶段 checkout/dependencies/compile/package 全部 succeeded、result.artifact=sim://artifacts/compile_d0456e88cb5bb2cc584d2ac50b47dbe1。

## 基线来源核验
`artifacts/dev-flow/worktree/baseline.json` 记录的 snapshot_id=97212fd6…，其 manifest 中 color.go/color_test.go/README.md 的 sha256 与 `git show HEAD:…` 的 sha256 一致，确认该快照对应给定原始源码（原始基线），未覆盖候选 CI。

## 与候选工件关系
- 基线工件：`sim://artifacts/compile_d0456e88cb5bb2cc584d2ac50b47dbe1`（ref=97212fd6…，原始源码）
- 候选工件：`sim://artifacts/compile_00496b305995e08e5710c56936850452`（ref=7d88e891…，本轮 CI 成功工件）
- 二者 ref 与 artifact 引用均不同，满足 baseline 与 candidate 必须不同的要求。

## 证据
- create.json / get.json / logs.json / metrics_0001..0010.json（本目录）
