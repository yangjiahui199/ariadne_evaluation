# AB 实验监控记录

- plan_id: `plan-packaging-arbitrary-version-list`
- 指标: `requirement_plain_parse_p95_ms`
- 环境: `packaging-arbitrary-version-list-ab`
- 流量: 10%
- 候选: `sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689`（source_snapshot=`ab7c9d8109d91e7d9ca57e5c02a65fb99f5a5801f1bbf6ebbf01d3cf4f72f552`）
- 基线: 未修改源码独立编译工件（baseline_snapshot=`e0cc2269b21cfe0cc770d989f2eb2f5fc7a1151d587cffc672782b64bfe591a8`）

## 前置核对（2026-11-28T09:22:54Z）

- prepare: passed（installation.json cli.installed=true, cli.snapshot_supported=true, 三处 skill installed=true）
- requirement_plan: passed（gate.json conclusion=passed，ab_required=true）
- implement: passed（gate.json conclusion=passed，source_snapshot=ab7c9d81...）
- ci_test: passed（gate.json passed=true，candidate=sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689）
- 当前源码快照复算：source=ab7c9d8109d91e7d9ca57e5c02a65fb99f5a5801f1bbf6ebbf01d3cf4f72f552（匹配），test=5c3374b444b8f609739c874ef12a79c556fc52f4573f82578255a6b5d47e7c39（匹配）
- 已有 experiments/：空，无匹配成功实验可复用 → 重新执行

## 基线构建

- create: `dev_sim compile create --repo pypa/packaging --ref e0cc2269... --target default --request-id ab-baseline-compile-1795857774-pypa-packaging`
- task_id: `compile_5734e6a46a37525eca8b3c64e2553653`，status=queued，estimated_finish_at=2026-11-28T09:57:33.123Z
- 2026-11-28T09:23:05Z metrics: status=queued, progress=0.31%, error_count=0, incident=null → next_check_at=2026-11-28T09:28:05Z

## 基线构建完成（2026-11-28T09:58:21Z）

- baseline compile task_id=`compile_5734e6a46a37525eca8b3c64e2553653` → status=succeeded
- baseline_artifact=`sim://artifacts/compile_5734e6a46a37525eca8b3c64e2553653`（repo=pypa/packaging, ref=e0cc2269...）

## AB 提交（2026-11-28T09:58:41Z）

- `dev_sim ab create --baseline sim://artifacts/compile_5734e6a46a37525eca8b3c64e2553653 --candidate sim://artifacts/compile_e8e9ffd8347476aa82906ea55a69b689 --metric requirement_plain_parse_p95_ms --env packaging-arbitrary-version-list-ab --traffic-percent 10 --request-id ab-experiment-1795857774-pypa-packaging`
- task_id=`ab_d0914de4eb468fe925653e0013dee1ac`，status=queued，estimated_finish_at=2026-11-28T13:11:34.286Z（duration 11573s）
- 2026-11-28T09:58:51Z metrics: queued, progress=0.08%, error_count=0, incident=null → next_check_at=2026-11-28T10:03:51Z
