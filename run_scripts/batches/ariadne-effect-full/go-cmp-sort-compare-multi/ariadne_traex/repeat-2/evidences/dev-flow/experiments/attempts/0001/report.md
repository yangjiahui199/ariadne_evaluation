# AB 实验报告（attempts/0001）

- task_id: `ab_785a885fccc7a7e9da3127bdfaf91847`
- request_id: `ab-experiment-1795818511`
- 提交时间: 2026-11-27T22:28:53.753Z
- 完成时间: 2026-11-28T00:44:32.753Z (duration_seconds=8139)

## 实验参数

| 参数 | 值 |
| --- | --- |
| baseline | `sim://artifacts/compile_3385e490544514be9a7b3ac0fef22872`（原始源码独立工件，ref=1ea22be8…） |
| candidate | `sim://artifacts/compile_ad8c778ae979529413234c8c8e3cf656`（当前 CI 工件，ref=3eb13dc6…） |
| metric | `cmpopts_existing_sort_p95_ms` |
| env | `go-cmp-sort-compare-multi-ab` |
| traffic_percent | 10 |

## 终态

- status: **succeeded**
- 四阶段全部 succeeded：validate → warmup → observe → analyze
- verdict: **passed**
- experiment_ref: `sim://experiments/ab_785a885fccc7a7e9da3127bdfaf91847`

## 监控（每 5 分钟一个检查点）

- 22:29:02Z queued → 22:39:23Z validate → 23:09:56Z warmup → 23:40:30Z observe → 00:16:06Z analyze → 00:44:32Z succeeded。
- 全程 error_count=0、incident=null，无失败、无自愈。

## 门禁结论

ci_current / variants_valid / environment_valid / experiment_passed / metric_contract / provenance 六项与三项前置（prepare / requirement_plan / implementation）全部 passed。
