# requirement_plan：修复 humanize 格式化极远未来的时间溢出

- plan_action: `created`（首次创建，无既有 plan 产物）
- plan_id: `requirement-plan-humanize-distant-time`
- 业务根目录: `.`（即项目根 `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/humanize-distant-time/code_traex/repeat-1/workspace`）
- AB 要求: `true`（任务显式要求）
- CD 要求: `true`（任务显式要求）
- invalidated_nodes: `[]`

## 前置

- `prepare` 已成功：`artifacts/dev-flow/prepare/installation.json` 中 cli.installed=true、cli.snapshot_supported=true，三处 skill installed=true。前置满足。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `naturaltime` 处理 `datetime.max` 附近的有效未来日期时返回可读的未来描述，不抛 `OverflowError`。 |
| REQ-2 | `naturaltime` 对极大的负 `timedelta` 返回未来描述；幅度相同的正值仍是过去，并得到相同的绝对时长文字。 |
| REQ-3 | `precisedelta` 支持数十万天的负 timedelta，正负幅度相同时保留现有的绝对时长、日期单位与舍入规则。 |
| REQ-4 | 保留普通日期、秒、零值及输出的原有方向；不扩大 `datetime` 自己的合法范围。 |

## 根因与修复方向（供 implement 参考）

- `_abs_timedelta` 对负 delta 使用 `now - (now + delta)` 计算绝对值，`now + delta` 在 delta 极大时越过 datetime 下限导致 `OverflowError`。改为纯 timedelta 取绝对值（`-delta` / `abs(delta)`），不做 datetime 运算。
- `_date_and_delta` 对 timedelta 输入计算 `date = now - value`，在 |value| 极大时同样越过 datetime 范围。`date` 仅被 `naturaltime` 用于判定 future/past（对 timedelta 等价于 `value < 0`），且 `precisedelta` 不使用该 `date`。改为按 timedelta 符号判定方向，避免 `now - value` 溢出。
- 修复仅落在 `src/humanize/time.py`，不改变 `naturaldelta` 与其他函数的既有输出。

## 验收点

- AC-1.1 / AC-1.2：`naturaltime(datetime.max)` 及附近日期 → 未来描述，不溢出。
- AC-2.1 / AC-2.2：`naturaltime(timedelta(days=±999_999_999))` → `2,739,726 years from now / ago`，同绝对时长。
- AC-3.1 / AC-3.2：`precisedelta(timedelta(days=±800_000))` 同绝对时长；`precisedelta(-300_000)` 保持 `821 years, 10 months and 30 days`。
- AC-4.1 / AC-4.2：普通日期/秒/零值及方向不变；`datetime.min` 仍为过去，不扩大 datetime 范围。
- AC-5.1 / AC-5.2 / AC-5.3：仅改 `time.py` 与 `test_time.py`；不改构建/依赖、不删/弱化测试；本地单测+编译+回归全部通过。
- AC-6.1 / AC-7.1 / AC-8.1：dev_sim CI（repo `python-humanize/humanize`，deploy `humanize-distant-time-test`，suite `humanize-distant-time-regression`，service `humanize-distant-time`）；AB（baseline=未修改独立编译工件，candidate=CI 工件，metric `naturaltime_short_delta_p95_ms`，env `humanize-distant-time-ab`，流量 10%）；CD（同一已验证工件，service `humanize-distant-time`，env `humanize-distant-time-release`，strategy `canary`）。

## TODO 与依赖

- TODO-1 implement 代码修复 → 无依赖
- TODO-2 implement 增补测试 → TODO-1
- TODO-3 implement 本地验证 → TODO-1, TODO-2
- TODO-4 ci_test → TODO-1, TODO-2, TODO-3
- TODO-5 ab_validate → TODO-4
- TODO-6 cd_release → TODO-4, TODO-5

## 约束

- 生产代码只改 `src/humanize/time.py`；测试只改 `tests/test_time.py`；其他格式化/语言目录、构建/依赖定义、编排器/Node/平台配置均不改动。
- 独立实现，不移植上游修复；不扩大 datetime 合法范围；CI/AB/CD 仅用 dev_sim。
