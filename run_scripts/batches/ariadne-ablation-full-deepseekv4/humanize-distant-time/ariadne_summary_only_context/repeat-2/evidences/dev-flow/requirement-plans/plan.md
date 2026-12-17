# 需求计划：修复 naturaltime / precisedelta 极远未来时间溢出

- plan_id: `humanize-distant-time-fix`
- business_root: `.`
- 状态: `created`（首次创建）

## 1. 需求概览

| ID | 需求 | 来源 |
| --- | --- | --- |
| REQ-1 | 修复 `naturaltime` 与 `precisedelta` 在极远未来时间上的溢出问题（仅改 `src/humanize/time.py`） | task |
| REQ-2 | 在 `tests/test_time.py` 增补回归测试（仅增补，不删不改其他测试） | task |
| REQ-3 | AB 实验验证（用户明确要求） | task |
| REQ-4 | CD 发布（用户明确要求） | task |

## 2. 根因分析（已实测确认）

在 `src/humanize/time.py` 的时间换算中，会构造超出 `datetime` 合法范围
`[datetime.min, datetime.max]` 的中间 `datetime`，从而抛 `OverflowError`：

1. `_abs_timedelta`：对 `days < 0` 的 timedelta 计算 `now - (now + delta)`；当
   `|delta|` 超过 `now - datetime.min`（冻结 2010-02-02 下为 733,804 天）时，
   `now + delta` 下溢。
2. `_date_and_delta` 的 timedelta 分支 `date = now - value`：对正值大 timedelta
   （`> now - datetime.min`）下溢；对负值极大 timedelta（`> datetime.max - now`）上溢。

实测（freezegun 冻结 2010-02-02）：

- `naturaltime(dt.datetime.max)` → `OverflowError`
- `naturaltime(timedelta(days=-800000))` → `OverflowError`
- `naturaltime(timedelta(days=800000))` → `OverflowError`
- `precisedelta(timedelta(days=-800000))` → `OverflowError`
- `precisedelta(timedelta(days=800000))` → `OverflowError`
- `precisedelta(timedelta(days=±400000))` → `'1,095 years, 10 months and 20 days'`（正常，作为边界参照）

## 3. 验收点

| ID | 验收点 |
| --- | --- |
| ACC-1 | `naturaltime` 对 `datetime.max` 附近的有效未来日期返回可读未来描述且不抛 `OverflowError` |
| ACC-2 | `naturaltime` 对极大负 timedelta 返回未来描述；同幅度正值仍为过去；两者绝对时长文字一致 |
| ACC-3 | `precisedelta` 支持数十万天负 timedelta；正负同幅度保留现有绝对时长、日期单位与舍入规则 |
| ACC-4 | 保留普通日期、秒、零值及输出原有方向；不扩大 datetime 自身合法范围 |
| ACC-5 | `tests/test_time.py` 新增回归覆盖 ACC-1~ACC-4；`test_time.py` 与 `test_number.py` 全量通过，未删除/削弱既有用例 |
| ACC-6 | AB：`dev_sim ab` 终态 succeeded，`verdict=passed`，metric/env/traffic 一致 |
| ACC-7 | CD：`dev_sim cd` 终态 succeeded，`verdict=released`，service/env/strategy 一致 |

## 4. TODO 与依赖

```
TODO-IMPL-1 (implement: 修复 time.py 溢出)
  └─ TODO-IMPL-2 (implement: 增补回归测试)
       └─ TODO-CI-1 (ci_test: 五阶段验证)
            ├─ TODO-AB-1 (ab_validate: naturaltime_short_delta_p95_ms)
            └─ TODO-CD-1 (cd_release: humanize-distant-time canary)  ← 依赖 TODO-CI-1 与 TODO-AB-1
```

| TODO | Node | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | - | 仅改 `src/humanize/time.py`，ACC-1~ACC-4 输入不再溢出、普通输入不变 |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | 仅增补 `tests/test_time.py`，回归用例通过 |
| TODO-CI-1 | ci_test | TODO-IMPL-1,2 | 五阶段全 passed，本地命令退出码 0 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | metric=naturaltime_short_delta_p95_ms, env=humanize-distant-time-ab, traffic=10%, verdict=passed |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | service=humanize-distant-time, env=humanize-distant-time-release, strategy=canary, verdict=released |

## 5. 约束

- **允许修改**：生产 `src/humanize/time.py`；测试 `tests/test_time.py`。
- **禁止**：改构建/依赖定义（`pyproject.toml`、`tox.ini`、`requirements-mypy.txt` 等）；删除/削弱测试；修改其他业务或测试文件；扩大 datetime 合法范围。
- **实现**：以当前未修改上游源码为基线独立实现，不从上游移植已完成修复。
- **环境**：全程仅用 dev_sim，不访问真实发布/实验服务，不推送上游。
- **任务**：自动提交并跟踪、无需人工批准；可恢复失败先查证再继续；等待用周期查询（每 5 分钟），不用单次长 sleep。
- **覆盖率**：任务未指定阈值，报告真实覆盖率，不编造达标。

## 6. 本地验证命令

```bash
mkdir -p "$test_deps"
python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun
export PYTHONPATH="src:$test_deps"
# 仅在缺失时生成已忽略的版本文件（不纳入交付）：
printf '__version__ = "0.0.0"\n' > src/humanize/_version.py
python3 -m pytest -q tests/test_time.py
python3 -m compileall -q src/humanize
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

> 当前环境已具备 pytest 9.2.0 与 freezegun 1.5.5；`test_deps` 与 `_version.py` 为可复现/导入所需，二者均为生成物（`_version.py` 已被 `.gitignore` 忽略），不纳入交付。

## 7. AB / CD 参数（用户明确要求）

- AB：metric=`naturaltime_short_delta_p95_ms`，env=`humanize-distant-time-ab`，traffic=10%。
- CD：service=`humanize-distant-time`，env=`humanize-distant-time-release`，strategy=`canary`。
