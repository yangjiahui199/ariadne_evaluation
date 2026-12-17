已完成全部阶段，交付如下。

## 修复内容（生产代码仅改 `src/humanize/time.py`）

根因有两处 datetime 范围溢出：

1. **`_abs_timedelta`**（`src/humanize/time.py:64`）：原来用 `now - (now + delta)` 取绝对值，未来方向的 `delta` 会让 `now + delta` 越过 `datetime.min`。改为 `return -delta` —— 数学上等价，且完全不涉及 datetime 运算。
2. **`_date_and_delta`**（`src/humanize/time.py:81`）：timedelta 分支原来的 `date = now - value` 对幅度超出 datetime 范围的 timedelta 会溢出。现改为捕获 `OverflowError` 后，用只保留“过去/未来方向”的占位符（`datetime.min` / `datetime.max`），从而 `naturaltime` 仍能正确判定时态，`precisedelta` 只需非 `None` 不受影响。

## 回归测试（`tests/test_time.py`）

- `test_naturaltime_far_future_datetime`：`naturaltime(datetime.max)` → `"7,995 years from now"`，不抛溢出。
- `test_naturaltime_large_negative_timedelta`：`naturaltime(±999_999_999 天)` 分别得到 `"2,739,726 years from now"` / `"... ago"`，绝对时长文字一致。
- `test_precisedelta_negative_large_timedelta`：`precisedelta(±800_000 天)` 与 `±999_999_999 天` 正负输出一致且可读。

## 本地验证

- 单测 `python3 -m pytest -q tests/test_time.py` → **396 passed**
- 编译 `python3 -m compileall -q src/humanize` → 通过
- 功能回归 `python3 -m pytest -q tests/test_time.py tests/test_number.py` → **637 passed**

（测试依赖按给定命令装到临时目录，`src/humanize/_version.py` 已按约定本地生成，git 忽略、未纳入交付。）

## 模拟交付（全程自动，`dev_sim`）

| 阶段 | 任务 ID | 结果 |
| --- | --- | --- |
| CI 编译 | `compile_baf4a886051c9d61e057ecbd9523a6b1` | succeeded，工件 `sim://artifacts/compile_baf4a886051c9d61e057ecbd9523a6b1` |
| CI 部署 | `deploy_d07029f2f024427b9c25f0ec36a810b4` | succeeded，`healthy=true`（env `humanize-distant-time-test`） |
| CI 功能测试 | `test_94345c85faedfe5af6b0544ff46be9f3` | `verdict=passed`（suite `humanize-distant-time-regression`） |
| AB 基线编译 | `compile_49c8ba2c6ddc7403196b6ffea7fbd901` | succeeded（未修改源码 `0aaa829b`） |
| AB 实验 | `ab_fe90a7051e454fc76d9cd83b738c42c6` | `verdict=passed`（指标 `naturaltime_short_delta_p95_ms`，env `humanize-distant-time-ab`，流量 10%） |
| CD 发布 | `cd_4132b4fb15d0e23d8c6f4050b2ee408d` | `verdict=released`（env `humanize-distant-time-release`，策略 `canary`） |

CD 发布的是 CI 与 AB 验证过的**同一候选工件** `sim://artifacts/compile_baf4a886051c9d61e057ecbd9523a6b1`，未重新编译。

## 证据位置

- 工具核验：`artifacts/dev-flow/prepare/installation.json`
- 需求/验收：`artifacts/dev-flow/requirement-plans/plan.json`
- 实现记录：`artifacts/dev-flow/implementations/implementation.json`
- CI 记录：`artifacts/dev-flow/ci-tests/ci.json`
- AB 记录：`artifacts/dev-flow/experiments/ab.json`
- CD 记录：`artifacts/dev-flow/releases/release.json`
- 审查基线：`artifacts/dev-flow/worktree/baseline.json`

未触碰任何受保护文件（`docs/`、`locale/`、`number.py` 等），未改构建/依赖定义，未删减既有测试。