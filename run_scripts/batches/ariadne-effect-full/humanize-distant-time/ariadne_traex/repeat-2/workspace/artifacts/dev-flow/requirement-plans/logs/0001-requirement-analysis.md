# requirement_plan 分析与门禁自检记录

- 时间：2026-11-27T17:08:17Z
- 动作：created（首次创建，无既有 plan.json/result.json）

## 需求分析

1. 用户需求完整读取自 turns.jsonl seq 1，含功能与兼容性 1-4、修改范围、本地验证、CI/AB/CD 模拟交付参数。
2. 溢出根因（实测确认，非推测）：
   - `_abs_timedelta(delta)` 对负 delta 执行 `now - (now + delta)`；当 `now + delta` 越过 `datetime.min`（约 2026 年往前 73.9 万天）时抛 `OverflowError`。实测 `naturaltime(dt.datetime.max)`、`naturaltime(timedelta(days=-999999999))` 均抛 OverflowError。
   - `_date_and_delta` 对 timedelta 分支执行 `date = now - value`；超大正/负 timedelta（如 ±999999999 天、±800000 天）时越界。实测 `naturaltime(timedelta(days=999999999))`、`precisedelta(timedelta(days=±800000))` 均抛 OverflowError。
   - 结论：tense（未来/过去）与绝对值可由 timedelta 符号与 `abs()`/取负得到，不依赖构造可能越界的中间 datetime。`naturaldelta`/`precisedelta` 的数值/舍入逻辑无需改变。
3. 关键验收值（freezegun 冻结 now=2010-02-02 下用现有 naturaldelta/precisedelta 数值逻辑对正幅度计算得到，均为稳定值）：
   - `naturaltime(dt.datetime.max)` → "7,995 years from now"
   - `naturaltime(timedelta(days=-999999999))` → "2,739,726 years from now"；正值 → "2,739,726 years ago"
   - `precisedelta(timedelta(days=±800000))` → "2,191 years, 9 months and 10 days"
   - `precisedelta(timedelta(days=±300000))` → "821 years, 10 months and 30 days"（保留锚点）
4. 范围约束 C1-C8 全部源自用户需求，未擅自放宽。
5. AB/CD TODO 仅在用户明确要求（模拟交付段）时生成：AB 指标 `naturaltime_short_delta_p95_ms`、环境 `humanize-distant-time-ab`、流量 10%；CD 服务 `humanize-distant-time`、环境 `humanize-distant-time-release`、策略 `canary`，复用同一工件不重新编译。已记录 user_source。

## 五项门禁自检

- requirements_complete：R1-R4 覆盖用户功能点 1-4，C1-C8 覆盖修改范围/独立实现/不削弱测试/交付约束，AB/CD 要求落入 TODO-ab-1/TODO-cd-1。→ passed
- acceptance_traceable：A1→R1/R4、A2→R2/R4、A3→R3/R4、A4→R4、A5→R4；每条需求均有验收覆盖，验收均可测试。→ passed
- todos_traceable：TODO-impl-1/ci-1/ab-1/cd-1 均声明 requirement_ids 与 acceptance_ids；A1-A5 均被至少一个 TODO 覆盖，AB/CD TODO 有 user_source。→ passed
- dependencies_valid：依赖图 TODO-impl-1 → TODO-ci-1 → TODO-ab-1 → TODO-cd-1，且 TODO-cd-1 同时依赖 TODO-ci-1 与 TODO-ab-1；无自依赖、无环、阶段顺序正确。→ passed
- policy_preserved：C1-C8 全部保留，未放宽；生产代码仅 time.py、测试仅 test_time.py 增补、不改构建/依赖、不删弱测试、不移植上游修复、不扩大 datetime 范围。→ passed

## 结论

五项门禁全部 passed，落完整产物后原子发布 result.json（conclusion=succeeded、plan_action=created、invalidated_nodes=[]）。
