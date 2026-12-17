# 需求与执行计划：修复 humanize.time 极远未来/极大负 timedelta 溢出

## 目标

修复 `src/humanize/time.py` 中时间格式化接口在极远未来日期或极大负 timedelta 下，因越过 datetime 可表示范围而抛 `OverflowError` 的问题。修复必须保留普通日期、秒数、零值与输出方向，且不扩大 datetime 合法范围。

## 根因分析（已本地复现）

- `_abs_timedelta(delta)` 对负 timedelta 用 `now - (now + delta)` 求绝对值；当 `now + delta` 越过 datetime 下限（约 2010-02-02 起 733,043 天）时抛 `OverflowError`。
- `_date_and_delta(value)` 对 timedelta 用 `date = now - value` 计算方向；正极大 timedelta 下溢 datetime.min，负极大 timedelta 上溢 datetime.max，均抛 `OverflowError`。
- 复现证据（freeze_time('2010-02-02')）：
  - `naturaltime(dt.datetime.max)` → `OverflowError`
  - `naturaltime(dt.timedelta(days=-999_999_999))` → `OverflowError`
  - `naturaltime(dt.timedelta(days=999_999_999))` → `OverflowError`
  - `precisedelta(dt.timedelta(days=-800_000))` → `OverflowError`

## 修复方向（独立最小修复，非上游移植）

1. `_abs_timedelta`：负 timedelta 直接取负（`-delta`），不再走 datetime 算术。
2. `_date_and_delta`：timedelta 分支的 `date = now - delta` 捕获 `OverflowError`，仅保留方向（负 → 未来回退 datetime.max；正 → 过去回退 datetime.min），正常路径不变。

## 有效需求

- **R1** naturaltime 对 datetime.max 附近有效未来日期可读且不溢出。
- **R2** naturaltime 对极大负 timedelta 返回未来描述，正负等幅绝对时长文字一致。
- **R3** precisedelta 支持数十万天负 timedelta，正负等幅保留绝对时长、日期单位与舍入规则。
- **R4** 保留既有行为，不扩大 datetime 合法范围。

## 验收标准（预期值已在本地以修复原型验证）

| ID | 断言 |
| --- | --- |
| A1 | `naturaltime(dt.datetime.max)` == `7,995 years from now` |
| A2 | `naturaltime(dt.datetime(9999,1,1))` == `7,994 years from now` |
| A3 | `naturaltime(dt.timedelta(days=-999_999_999))` == `2,739,726 years from now` |
| A4 | `naturaltime(dt.timedelta(days=999_999_999))` == `2,739,726 years ago` |
| A5 | `naturaltime(dt.timedelta(days=±100_000_000))` == `273,973 years from now/ago` |
| A6 | `precisedelta(dt.timedelta(days=-800_000))` == `2,191 years, 9 months and 10 days` |
| A7 | `precisedelta(dt.timedelta(days=800_000))` 与 A6 一致；`±900_000` == `2,465 years and 9 months` |
| A8 | 既有 tests/test_time.py 与 tests/test_number.py 全量通过 |
| A9 | 既有锚点：`now`、`-10000 天`、`datetime.min`、`naturaldelta(-999_999_999)` 行为不变 |
| A10 | compileall src/humanize 与本地验证命令全部退出码 0 |

## TODO

- **TODO-1 (implement)** 修复 `_abs_timedelta` 负值绝对值计算。
- **TODO-2 (implement)** 修复 `_date_and_delta` timedelta 分支 date 溢出。
- **TODO-3 (test)** tests/test_time.py 增补边界回归。
- **TODO-4 (ci)** 本地验证门禁（pytest、compileall、功能回归）。
- **TODO-5 (ci)** 五阶段 CI。
- **TODO-6 (ab)** AB 对照实验（用户明确要求）。
- **TODO-7 (cd)** CD 发布（用户明确要求）。

## 约束

- 仅改 `src/humanize/time.py` 与 `tests/test_time.py`；不改其他格式化/语言目录；不移植上游修复；不改构建与依赖；不删除或削弱测试；不扩大 datetime 合法范围。

详细 JSON 见 `plan.json`。
