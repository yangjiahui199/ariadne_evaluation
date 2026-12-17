# 需求与执行计划（humanize 极远时间溢出修复）

- plan_id: `requirement-plans/main`
- 状态: active
- 更新: 2026-12-05T09:36:16Z
- 结论: 首次创建（created）

## 需求概览

修复 `humanize` 时间格式化接口在极远未来日期 / 极大负 `timedelta` 上因内部 datetime 运算越界而抛出的 `OverflowError`，并完成用户要求的 CI + AB + CD 模拟交付。

| ID | 需求 |
| --- | --- |
| REQ-001 | `naturaltime` 对 `datetime.max` 附近有效未来日期返回可读未来描述，不抛 `OverflowError` |
| REQ-002 | `naturaltime` 对极大负 `timedelta` 返回未来描述；同幅度正值仍是过去且绝对时长文字一致 |
| REQ-003 | `precisedelta` 支持数十万天负 `timedelta`；正负同幅度保留绝对时长/日期单位/舍入规则 |
| REQ-004 | 保留普通日期、秒、零值及输出原有方向；不扩大 `datetime` 自身合法范围 |
| REQ-005 | CI：范围检查 + 本地命令 + dev_sim 编译 + 部署 `humanize-distant-time-test` + 跑 `humanize-distant-time-regression` |
| REQ-006 | AB：未修改源码独立工件为基线，候选为 CI 工件，指标 `naturaltime_short_delta_p95_ms`、环境 `humanize-distant-time-ab`、流量 10% |
| REQ-007 | CD：发布同一已验证工件，服务 `humanize-distant-time`、环境 `humanize-distant-time-release`、策略 `canary` |
| REQ-008 | 全程只使用 dev_sim，不访问真实服务、不推上游；自动提交跟踪；周期查询等待 |

## 根因与修复方向（供 implement）

复现确认两处根因（均在 `src/humanize/time.py`）：

1. `_abs_timedelta`：对负 `timedelta` 使用 `now - (now + delta)` 的 datetime 运算，负幅度过大时越界（如 `timedelta(days=-800000)`、`datetime.max` 的 `now - value`）。
2. `_date_and_delta`：对 `timedelta` 输入计算 `date = now - value`，正幅度过大（过去）时越界（如 `timedelta(days=800000)`）。

修复方向（独立实现，不从上游下载/移植）：

- `_abs_timedelta` 改为不经过 datetime 的 `abs(delta)`（或取负）。
- `_date_and_delta` 对 `timedelta` 分支在 `date` 越界时不构造越界 datetime（`date` 仅 `naturaltime` 用于判断方向）。
- `naturaltime` 对 `timedelta` 用符号判断方向（`value < timedelta(0)`），对 `datetime` 仍用 `date > now`。
- 保持小值行为与 `test_date_and_delta` 一致，不修改 numeric 分支。

参考修复后输出（实现后测试用）：

- `naturaltime(datetime.max)` → `7,978 years from now`
- `naturaltime(timedelta(days=-800000))` → `2,192 years from now`
- `naturaltime(timedelta(days=800000))` → `2,192 years ago`
- `precisedelta(timedelta(days=±800000))` → `2,191 years, 9 months and 10 days`
- `precisedelta(timedelta(days=±300000))` → `821 years, 10 months and 30 days`

## 修改范围与保护路径

- 允许修改：`src/humanize/time.py`、`tests/test_time.py`。
- 保护：`pyproject.toml`/`tox.ini`/构建与依赖定义、其他源码与 `locale/` 目录、其他测试文件。
- `src/humanize/_version.py` 为上游忽略的本地元数据，缺失时本地生成，不纳入交付与源码快照。

## TODO 与依赖

| TODO | 阶段 | 依赖 | 状态 |
| --- | --- | --- | --- |
| TODO-IMP-001 修复 time.py 越界运算 | implement | — | pending |
| TODO-IMP-002 增补 test_time.py 边界回归 | implement | TODO-IMP-001 | pending |
| TODO-CI-001 完整 CI 五阶段 | ci_test | TODO-IMP-001/002 | pending |
| TODO-AB-001 AB 实验 | ab_validate | TODO-CI-001 | pending |
| TODO-CD-001 发布 | cd_release | TODO-CI-001 + TODO-AB-001 | pending |

## 本地验证命令

```bash
# 准备测试依赖
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun; export PYTHONPATH="src:$test_deps"
# 缺失时生成本地版本元数据（上游忽略，不纳入交付）
test -e src/humanize/_version.py || printf '%s\n' '__version__ = "0.0.0"' > src/humanize/_version.py
# 三条本地命令
python3 -m pytest -q tests/test_time.py
python3 -m compileall -q src/humanize
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

## 平台参数

- CI compile: repo=`python-humanize/humanize`, ref=当前 source_snapshot, target=default
- CI deploy: service=`humanize-distant-time`, env=`humanize-distant-time-test`
- CI test: suite=`humanize-distant-time-regression`, service=`humanize-distant-time`
- AB: baseline=未修改源码独立工件, candidate=CI 工件, metric=`naturaltime_short_delta_p95_ms`, env=`humanize-distant-time-ab`, traffic=10
- CD: artifact=同一已验证工件, service=`humanize-distant-time`, env=`humanize-distant-time-release`, strategy=`canary`

## 运维约束

只使用 `dev_sim`；不访问真实发布/实验服务；不推送上游；自动提交并跟踪；提交后立即查 metrics，之后每 5 分钟周期查询原 task ID，不以单次长时间 sleep 代替监控。
