# AB 实验验证记录（dev_flow_ablation/ab_validate）

- 前置核验：prepare / requirement_plan / implement / ci_test 四项证据全部 passed；CI 成功工件
  `sim://artifacts/compile_5142ec6bfe938743a427ac967cb092a8`（source_snapshot=90481470...）可复用。
- 基线：原始源码（git HEAD）单独工件。原始 source snapshot 在临时目录复算为
  `6c7d4d688c40c40295a1e3ab9035662f51c77bffd76649439a6e4ac3cd8b95dc`（color.go 原始 sha256
  c62ae0b26... 与 worktree/baseline.json 一致）。`dev_sim compile create --repo fatih/color --ref
  6c7d4d68... --target default` 产出独立基线工件 `sim://artifacts/compile_981b5d8564403bda36759ba5d441d669`，
  task_id=compile_981b5d8564403bda36759ba5d441d669，独立记录于 baseline-build/，未覆盖候选 CI 工件。
- 实验提交：`dev_sim ab create --baseline sim://artifacts/compile_981b5d8564403bda36759ba5d441d669
  --candidate sim://artifacts/compile_5142ec6bfe938743a427ac967cb092a8 --metric color_existing_sprint_p95_ms
  --env fatih-color-writer-count-multi-ab --traffic-percent 10 --request-id ab-full-20261205T130440Z-0001`。
  返回 task_id=ab_51257626c5d6c38b8d7ab2c2e61f8ba2。
- 监控：提交后立即查 metrics，之后每 5 分钟查原 ID（无单次超过 20 分钟的 sleep、无脚本/后台循环代查）。
  观测均无 error_metrics（error_count=0、incident=null），阶段 validate→warmup→observe→analyze 依次 succeeded。
- 终态：`dev_sim ab get ab_51257626c5d6c38b8d7ab2c2e61f8ba2` 返回 status=succeeded、
  result.verdict=passed、report=sim://experiments/ab_51257626c5d6c38b8d7ab2c2e61f8ba2。
- 六项门禁（ci_current/variants_valid/environment_valid/experiment_passed/metric_contract/provenance）
  与三项前置（prepare_passed/requirement_plan_current/implementation_current）全部 passed。
- 全程仅用 dev_sim 模拟平台；未新增功能、未改动受评源码/测试/文档与原始基线；未执行 CD 发布。
