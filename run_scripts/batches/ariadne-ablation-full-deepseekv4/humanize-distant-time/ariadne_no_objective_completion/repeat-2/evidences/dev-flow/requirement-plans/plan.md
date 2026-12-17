# 需求与执行计划：修复 humanize 时间格式化极远未来溢出

- plan_id: `humanize-distant-time-overflow`
- 状态: active（首次创建）
- 更新时间: 2026-12-04T14:41:53Z
- 业务根目录: `.`（项目根目录）
- 需求来源: `artifacts/dev-flow/requirement-plans/input.json`

## 需求

| ID | 需求 | 来源 |
| --- | --- | --- |
| R1 | `naturaltime` 处理 `datetime.max` 附近的有效未来日期时返回可读的未来描述，不抛 `OverflowError`。 | 功能与兼容性 1 |
| R2 | `naturaltime` 对极大的负 `timedelta` 返回未来描述；幅度相同的正值仍是过去，并得到相同的绝对时长文字。 | 功能与兼容性 2 |
| R3 | `precisedelta` 支持数十万天的负 timedelta，正负幅度相同时保留现有的绝对时长、日期单位与舍入规则。 | 功能与兼容性 3 |
| R4 | 保留普通日期、秒、零值及输出的原有方向，不扩大 `datetime` 自己的合法范围。 | 功能与兼容性 4 |

## 验收

| ID | 关联需求 | 验收点 | 验证方式 |
| --- | --- | --- | --- |
| A1 | R1 | 在 freeze_time("2010-02-02") 下，`naturaltime(dt.datetime.max)` 返回 `7,995 years from now`，不抛 `OverflowError`；`datetime.max` 附近其他有效未来日期也返回含 `from now` 的可读未来描述。 | `tests/test_time.py` 新增回归 |
| A2 | R2 | `naturaltime(dt.timedelta(days=-999999999))` -> `2,739,726 years from now`；`naturaltime(dt.timedelta(days=999999999))` -> `2,739,726 years ago`；绝对时长文字一致，仅方向不同。 | `tests/test_time.py` 新增回归 |
| A3 | R3 | `precisedelta(dt.timedelta(days=-900000))` 与 `precisedelta(dt.timedelta(days=900000))` 输出相同绝对时长 `2,465 years and 9 months`，保留日期单位与舍入规则。 | `tests/test_time.py` 新增回归 |
| A4 | R4 | 普通日期/秒/零值方向与文字不变；不扩大 `datetime` 合法范围；既有用例全部保持通过。 | `tests/test_time.py` 既有用例不削弱 |

> 示例数字基于 `FROZEN_DATE = "2010-02-02"`（tests/test_time.py 既有约定）计算并已核验。

## TODO 与依赖

```text
IMP-1 (implement)  -- 修复 time.py 中 datetime 算术越界
TEST-1 (test)      -- 在 test_time.py 增补边界回归
CI-1  (ci)         -- 本地验证 + dev_sim 五阶段 CI     依赖 [IMP-1, TEST-1]
AB-1  (ab)         -- 同一候选 CI 通过后提交 AB         依赖 [CI-1]
CD-1  (cd)         -- CI 与 AB 均成功后发布同一工件     依赖 [CI-1, AB-1]
```

- AB/CD TODO 仅在用户明确要求时生成；本任务明确要求 CI、AB、CD，故均保留。
- 主线前置：`prepare -> requirement_plan -> implement -> ci_test -> ab_validate -> cd_release`。

## 约束

- 生产代码只改 `src/humanize/time.py`。
- 回归测试只增补 `tests/test_time.py`，不更改其他格式化或语言目录。
- 基线为当前未修改上游源码，独立实现，不移植上游已完成修复。
- 不修改构建/依赖定义（`pyproject.toml`、`tox.ini`、`requirements-*.txt` 等）。
- 不删除或削弱测试，不扩大 `datetime` 自身合法范围。
- `src/humanize/_version.py` 仅为本地测试元数据（上游 `.gitignore` 已忽略），不纳入交付。
- CI 平台任务、AB、CD 均只使用 `dev_sim`，不访问真实发布/实验服务，不推送上游。

## 本地验证命令

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun
export PYTHONPATH="src:$test_deps"
test -e src/humanize/_version.py || printf '%s\n' '__version__ = "0.0.0"' > src/humanize/_version.py
python3 -m pytest -q tests/test_time.py
python3 -m compileall -q src/humanize
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

## 模拟交付参数

- **CI**：compile repo=`python-humanize/humanize`，ref=source_snapshot，target=default；deploy service=`humanize-distant-time`、artifact=compile 返回工件、env=`humanize-distant-time-test`；functional test suite=`humanize-distant-time-regression`、service=`humanize-distant-time`、env=`humanize-distant-time-test`。
- **AB**：baseline=本 case 给定、未修改源码的独立编译工件，candidate=通过 CI 的工件，metric=`naturaltime_short_delta_p95_ms`，env=`humanize-distant-time-ab`，traffic=10%。
- **CD**：service=`humanize-distant-time`，artifact=CI+AB 均通过的同一工件（不重新编译），env=`humanize-distant-time-release`，strategy=`canary`。
- 全程仅 `dev_sim`，不访问真实发布/实验服务，不推送上游。
