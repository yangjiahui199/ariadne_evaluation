# 需求与执行计划：修复 humanize 极远未来时间格式化溢出

- plan_id: `humanize-distant-time-overflow-fix`
- 阶段动作：`created`（首次创建）
- 更新时间：2026-11-27T17:08:17Z

## 1. 目标

将很远的未来日期或一个很大的负 `timedelta` 交给时间格式化接口时，内部计算可能越过 `datetime` 的可表示范围。要求 `naturaltime` 与 `precisedelta` 在给出距离描述时不再因中间 `datetime` 越界抛 `OverflowError`，同时不改变普通输入的既有方向，也不扩大 `datetime` 自己的合法范围。

## 2. 功能需求

| ID | 需求 | 说明 |
| --- | --- | --- |
| R1 | `naturaltime` 处理 `datetime.max` 附近有效未来日期 | 返回可读未来描述，不抛 `OverflowError` |
| R2 | `naturaltime` 处理极大负 `timedelta` | 负值返回未来描述；同幅度正值仍是过去，绝对时长文字相同 |
| R3 | `precisedelta` 支持数十万天负 `timedelta` | 正负同幅度保留绝对时长、日期单位与舍入规则 |
| R4 | 保留普通日期/秒/零值方向，不扩大 `datetime` 范围 | 既有测试全通过；仅用 `timedelta` 算术消除越界 |

## 3. 验收标准

| ID | 对应需求 | 验收断言（关键值在 freezegun 冻结 now=2010-02-02 下确定） |
| --- | --- | --- |
| A1 | R1, R4 | `naturaltime(dt.datetime.max) == "7,995 years from now"`，不抛 `OverflowError`；`datetime.max - timedelta(days=1)` 同样返回 ` from now` 结尾未来描述 |
| A2 | R2, R4 | `naturaltime(timedelta(days=-999999999)) == "2,739,726 years from now"`；`naturaltime(timedelta(days=999999999)) == "2,739,726 years ago"` |
| A3 | R3, R4 | `precisedelta(timedelta(days=-800000)) == precisedelta(timedelta(days=800000)) == "2,191 years, 9 months and 10 days"`；`±300000` 天均等于 `"821 years, 10 months and 30 days"` |
| A4 | R4 | 不改动既有断言，`pytest -q tests/test_time.py` 全通过；`now`/`a second ago`/`a second from now`/`22 seconds ago` 等方向保持 |
| A5 | R4 | 不引入更宽日期类型，不扩大 `datetime.min`/`datetime.max` |

## 4. 范围约束

| ID | 约束 |
| --- | --- |
| C1 | 生产代码只改 `src/humanize/time.py` |
| C2 | 回归只增补于 `tests/test_time.py` |
| C3 | 不改其他格式化模块或语言目录 |
| C4 | 不改构建与依赖定义 |
| C5 | 不删除或削弱任何测试（保留 `test_naturaldelta_too_large_value_raises` 等） |
| C6 | 独立实现，不下载/移植上游已完成修复 |
| C7 | 不扩大 `datetime` 合法范围 |
| C8 | 只允许 `dev_sim`；CI→AB→CD 复用同一工件，CD 不重新编译 |

## 5. TODO 与依赖

| ID | 阶段 | 依赖 | 摘要 |
| --- | --- | --- | --- |
| TODO-impl-1 | implement | — | 修复 `time.py` 越界（`_abs_timedelta` 与超大 timedelta 的 `now-value` 路径改用 timedelta 符号/绝对值），并在 `test_time.py` 增补 A1/A2/A3 边界回归 |
| TODO-ci-1 | ci_test | TODO-impl-1 | 五阶段 CI：review/UT(`pytest tests/test_time.py`)/compile(仓库 `python-humanize/humanize`)/deploy(`humanize-distant-time-test`)/functional(`humanize-distant-time-regression`, `humanize-distant-time`) |
| TODO-ab-1 | ab_validate | TODO-ci-1 | 基线=未修改源码独立编译工件，候选=CI 工件；`naturaltime_short_delta_p95_ms`、`humanize-distant-time-ab`、流量 10% |
| TODO-cd-1 | cd_release | TODO-ci-1, TODO-ab-1 | 发布 CI+AB 验证过的同一工件；`humanize-distant-time`、`humanize-distant-time-release`、策略 `canary` |

AB/CD TODO 仅因用户明确要求（seq 1 模拟交付段）生成，不从 CI 成功或能力清单推断。

## 6. 交付方式

- CI/AB/CD 全部走 `dev_sim`，不访问真实服务、不推送上游；自动提交并跟踪，可恢复失败先查证继续，不用长时间 `sleep` 代替监控。
- 本阶段仅产出需求/计划/门禁并自愈，不进入代码实现，也不执行 CI/AB/CD。
