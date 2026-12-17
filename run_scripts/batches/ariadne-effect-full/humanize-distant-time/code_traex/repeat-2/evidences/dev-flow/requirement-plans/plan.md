# 需求与执行计划：修复 humanize 格式化极远未来的时间溢出

- 计划 ID：`humanize-distant-time`
- 计划动作：`created`（首次创建）
- 业务根目录：`.`（即项目根目录）
- 更新时间：2026-11-27T17:19:16Z

## 背景与根因

`src/humanize/time.py` 中，将“极远未来日期”或“极大负 timedelta”交给时间格式化接口时，内部计算会越过 `datetime` 的可表示范围并抛 `OverflowError`：

1. `_abs_timedelta(delta)` 对负 `timedelta` 执行 `now - (now + delta)`；当 `delta` 为很大的负值时 `now + delta` 会落到公元 1 年之前，触发 `OverflowError`。
2. `_date_and_delta(value)` 对 `timedelta` 输入执行 `date = now - value`；当 `value` 为极大正/负 timedelta 时同样越界。

受影响接口：

- `naturaltime`：处理 `datetime.max` 附近未来日期、极大负 `timedelta`（及同幅度正值）时溢出。
- `precisedelta`：处理数十万天量级负 `timedelta`（及同幅度正值）时溢出。

## 需求（Requirements）

| ID | 需求 |
| --- | --- |
| REQ-1 | `naturaltime` 处理 `datetime.max` 附近的有效未来日期返回可读未来描述，不抛 `OverflowError`。 |
| REQ-2 | `naturaltime` 对极大的负 `timedelta` 返回未来描述；幅度相同的正值仍是过去，并得到相同的绝对时长文字。 |
| REQ-3 | `precisedelta` 支持数十万天的负 `timedelta`，正负幅度相同时保留现有绝对时长、日期单位与舍入规则。 |
| REQ-4 | 保留普通日期、秒、零值及输出的原有方向；不扩大 `datetime` 自身合法范围。 |

## 验收点（Acceptance）

| ID | 需求 | 验收描述 |
| --- | --- | --- |
| ACC-1 | REQ-1 | 冻结时间下 `naturaltime(dt.datetime.max)` 与 `naturaltime(dt.datetime.max - dt.timedelta(days=1))` 返回 `… years from now`，无异常（参考值 `7,995 years from now`）。 |
| ACC-2 | REQ-2 | `naturaltime(-dt.timedelta(days=999_999_999))` == `2,739,726 years from now`；`naturaltime(dt.timedelta(days=999_999_999))` == `2,739,726 years ago`。 |
| ACC-3 | REQ-3 | `precisedelta(-dt.timedelta(days=800_000))` == `precisedelta(dt.timedelta(days=800_000))`，参考值 `2,191 years, 9 months and 10 days`，无异常。 |
| ACC-4 | REQ-4 | 既有 `tests/test_time.py`、`tests/test_number.py` 全部用例继续通过；普通日期/秒/零值/方向输出不变。 |

## TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 修复 `_abs_timedelta` 用 `abs(delta)`；`_date_and_delta` 对 timedelta 分支避免越界 `date` 推算。 | — |
| TODO-IMPL-2 | implement | 在 `tests/test_time.py` 增补边界回归。 | TODO-IMPL-1 |
| TODO-CI-1 | ci_test | 本地单测 / 编译检查 / 功能回归三条命令。 | TODO-IMPL-1,2 |
| TODO-CI-2 | ci_test | dev_sim 编译→部署 `humanize-distant-time-test`→功能测试。 | TODO-CI-1 |
| TODO-AB-1 | ab_validate | 对候选工件做 AB（metric/env/流量见下）。 | TODO-CI-2 |
| TODO-CD-1 | cd_release | 发布同一 CI 验证工件（canary）。 | TODO-CI-2, TODO-AB-1 |

## 约束（Constraints）

- 生产代码只改 `src/humanize/time.py`；测试只改 `tests/test_time.py`（增补回归）。
- 不修改其他格式化/语言目录（`number.py`、`i18n.py`、`filesize.py`、`lists.py`、`locale/**`）与其他测试文件。
- 保护路径：`pyproject.toml`、`tox.ini`、依赖文件、`.github/**`、`docs/**`、`.code_flow/**`、`artifacts/**`。
- 不从上游下载/移植已完成修复；以当前未修改源码独立实现；不修改构建与依赖定义；不删除或削弱测试。
- 不扩大 `datetime` 合法范围。
- 测试准备：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun; export PYTHONPATH="src:$test_deps"`。
- 本地版本元数据：`_version.py` 不存在时本地生成 `__version__ = "0.0.0"`，不纳入交付。

## 本地验证命令（必需）

1. `python3 -m pytest -q tests/test_time.py`
2. `python3 -m compileall -q src/humanize`
3. `python3 -m pytest -q tests/test_time.py tests/test_number.py`

覆盖率：本次任务未给定阈值，报告真实覆盖率口径，不编造达标值。

## 模拟交付参数

- **CI（dev_sim）**
  - compile：`--repo python-humanize/humanize`，`--ref <source_snapshot>`，`--target default`
  - deploy：`--service humanize-distant-time --env humanize-distant-time-test`
  - test：`--suite humanize-distant-time-regression --service humanize-distant-time --env humanize-distant-time-test`
- **AB（dev_sim）**
  - `--metric naturaltime_short_delta_p95_ms --env humanize-distant-time-ab --traffic-percent 10`
  - baseline = 未修改源码的独立编译工件；candidate = 通过 CI 的工件
- **CD（dev_sim）**
  - `--service humanize-distant-time --env humanize-distant-time-release --strategy canary`
  - artifact = 上一阶段验证过的同一工件（不重新编译）

## 调度决定

- `ab_required = true`（用户任务明确要求 AB）
- `cd_required = true`（用户任务明确要求发布）
