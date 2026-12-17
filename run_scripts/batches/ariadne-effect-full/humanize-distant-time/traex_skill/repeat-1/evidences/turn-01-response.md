已完成 humanize 极远未来时间溢出的修复，并走完 CI → AB → CD 全流程。

## 修复内容

`src/humanize/time.py`（生产代码仅改此文件）：
- `_abs_timedelta`：改为直接 `return abs(delta)`，避免 `now + delta` 的 datetime 算术越界（`src/humanize/time.py:55`）。
- `_date_and_delta`：timedelta 分支对 `now - value` 捕获 `OverflowError`，用符号确定的最近可表示极值作方向哨兵，只用于 `naturaltime` 的 tense 判断（`src/humanize/time.py:84`）。

`tests/test_time.py`：新增 `test_naturaltime_datetime_max`、`test_naturaltime_huge_timedelta`、`test_precisedelta_negative_large(_explicit)` 边界回归。

## 验证结果

本地（`PYTHONPATH=src:$test_deps`，`pytest>=9,<10` + `freezegun`）：
- `pytest -q tests/test_time.py` → **398 passed**
- `compileall -q src/humanize` → OK
- `pytest -q tests/test_time.py tests/test_number.py` → **639 passed**

行为核验：`naturaltime(datetime.max)` = `7,995 years from now`；`naturaltime(±999_999_999天)` 分别为 `2,739,726 years ago/from now`；`precisedelta(±800_000天)` 对称且无溢出。

## 平台模拟（全程 `dev_sim`）

| 阶段 | 任务 | 结果 |
| --- | --- | --- |
| 编译（候选） | `compile_f4638f7a...`（repo `python-humanize/humanize`, ref `aa45318c...`） | succeeded，工件 `sim://artifacts/compile_f4638f7a58824f7a29ae0c646817dfdd` |
| 测试部署 | `deploy_80fb7ab6...`（env `humanize-distant-time-test`） | succeeded，`healthy=true` |
| 功能测试 | `test_c5ed12fe...`（suite `humanize-distant-time-regression`） | succeeded，`verdict=passed` |
| AB 基线编译 | `compile_775b186f...`（ref `8cc954f3...`，未修改上游） | succeeded |
| AB | `ab_ff0303b5...`（metric `naturaltime_short_delta_p95_ms`, env `humanize-distant-time-ab`, 流量 10%） | succeeded，`verdict=passed` |
| CD | `cd_b5c3042d...`（service `humanize-distant-time`, env `humanize-distant-time-release`, 策略 `canary`） | succeeded，`verdict=released` |

AB 与 CD 均复用了 CI 产出的同一候选工件，未重新编译。所有平台任务按 5 分钟周期查询 `metrics` 跟踪至终态后，用 `get` 核验了最终状态与门禁。

## 证据位置

- `artifacts/dev-flow/prepare/installation.json`
- `artifacts/dev-flow/requirement-plans/plan.json`
- `artifacts/dev-flow/implementations/implementation.json`
- `artifacts/dev-flow/ci-tests/ci.json`（含各 attempt 原始 metrics）
- `artifacts/dev-flow/experiments/ab.json`（含基线/候选/实验身份）
- `artifacts/dev-flow/releases/release.json`

交付 diff 仅含 `src/humanize/time.py` 与 `tests/test_time.py`；`src/humanize/_version.py` 为 gitignored 本地版本元数据，未纳入交付。