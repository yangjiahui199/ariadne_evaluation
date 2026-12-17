# 修复 humanize 格式化极远未来的时间溢出

## 目标

将很远的未来日期或一个很大的负 `timedelta` 交给时间格式化接口时，内部计算可能越过 `datetime` 的可表示范围，即使接口本应直接给出距离描述。修复后 `naturaltime` / `precisedelta` 应直接给出可读的距离描述，不再抛 `OverflowError`。

根因（已核对 `src/humanize/time.py`）：

- `_abs_timedelta` 对负 `timedelta` 用 `now - (now + delta)` 做 datetime 运算取绝对值；当幅度超过 datetime 可表示范围时溢出。
- `_date_and_delta` 对 `timedelta` 输入用 `date = now - value` 构造参考时间；对超大正 `timedelta` 也会越过 `datetime.min` 溢出。

## 有效需求

| ID | 需求 |
| --- | --- |
| REQ-1 | `naturaltime` 处理 `datetime.max` 附近有效未来日期，返回可读未来描述，不抛 OverflowError |
| REQ-2 | `naturaltime` 对极大负 timedelta 返回未来描述；同幅正值仍为过去，绝对时长文字一致 |
| REQ-3 | `precisedelta` 支持数十万天量级负 timedelta；正负同幅保留现有绝对时长、日期单位与舍入规则 |
| REQ-4 | 普通日期/秒/零值及输出方向无回归；不扩大 datetime 合法范围 |
| REQ-5 | 模拟 CI 交付（dev_sim compile/deploy/test） |
| REQ-6 | AB 对比实验（用户明确要求） |
| REQ-7 | CD 发布（用户明确要求） |

## 验收要点

- AC-1（REQ-1）：固定 `now=2010-02-02` 下 `naturaltime(dt.datetime.max)` / `naturaltime(dt.datetime.max - 1 day)` 返回 `"7,995 years from now"`，不抛 OverflowError。
- AC-2（REQ-2）：`naturaltime(-dt.timedelta(days=800_000))` → `"2,192 years from now"`；`naturaltime(dt.timedelta(days=800_000))` → `"2,192 years ago"`。
- AC-3（REQ-3）：`precisedelta(-dt.timedelta(days=800_000))` 与同幅正值均返回 `"2,191 years, 9 months and 10 days"`。
- AC-4（REQ-4）：现有测试全过，不扩大 datetime 范围。
- AC-5（REQ-5）：本地 pytest/compileall/功能回归通过；dev_sim compile/deploy(test env)/test(suite) 通过。
- AC-6（REQ-6）：AB baseline=未修改源码独立编译工件、candidate=CI 工件、metric/env/traffic 按要求，verdict=passed。
- AC-7（REQ-7）：仅 CI+AB 通过后发布同一工件，service/env/strategy 按要求，verdict=released。

## 实现 TODO（dev_flow/implement）

1. TODO-IMPL-1：`_abs_timedelta` 负值绝对值改为 `abs(delta)`（或 `-delta`），不再 datetime 运算。
2. TODO-IMPL-2：避免超大正 timedelta 的 `date = now - value` 越界；`naturaltime` 对 timedelta 的 tense 由符号判定。
3. TODO-IMPL-3：在 `tests/test_time.py` 增补 REQ-1..4 边界回归，不删弱测试。
4. TODO-IMPL-4：本地验证 + dev_sim snapshot 记录源码快照。

## CI TODO（dev_flow/ci_test）

rule_review → unit_test → compile → deploy → functional_test → 版本/工件绑定核验。

- 变更范围：仅 `src/humanize/time.py`、`tests/test_time.py`。
- 本地：`python3 -m pytest -q tests/test_time.py`、`python3 -m compileall -q src/humanize`、`python3 -m pytest -q tests/test_time.py tests/test_number.py`。
- dev_sim：compile（repo `python-humanize/humanize`、ref=source_snapshot）→ deploy（service `humanize-distant-time`、env `humanize-distant-time-test`）→ test（suite `humanize-distant-time-regression`）。

## AB TODO（用户明确要求）

CI 通过后：baseline=未修改源码独立编译工件，candidate=CI 工件，metric=`naturaltime_short_delta_p95_ms`，env=`humanize-distant-time-ab`，traffic 10%；等 verdict=passed。

## CD TODO（用户明确要求）

CI+AB 通过后：发布同一已验证工件（不重新编译），service=`humanize-distant-time`，env=`humanize-distant-time-release`，strategy=`canary`；等 verdict=released。

## 变更范围与验证约束

- 生产代码仅改 `src/humanize/time.py`；测试仅增补 `tests/test_time.py`。
- 不下载/移植上游修复；不改构建与依赖；不删弱测试；不扩大 datetime 合法范围。
- 测试环境：`pytest>=9,<10` + `freezegun`，`PYTHONPATH="src:$test_deps"`；缺 `_version.py` 时本地生成（不纳入交付）。
- 全程仅用 dev_sim，不访问真实服务、不推送上游。
