已完成全部工作。以下是最终结果。

## 代码修复（`src/humanize/time.py`）

问题的根源是 `_abs_timedelta` 用 `now - (now + delta)` 做 datetime 往返来取绝对值，当 `delta` 很大（或 `value` 接近 `datetime.max`）时 `now + delta` 会越界抛出 `OverflowError`。修复共三处：

1. **`_abs_timedelta`**：负数直接用 `-delta` 取绝对值（对合法 `timedelta` 永不越界），不再做 datetime 往返。
2. **`_date_and_delta`**：对 `timedelta` 输入，`date = now - value` 用 `try/except OverflowError` 保护；越界时 `date` 仅作为占位，因为方向由 `naturaltime` 直接从符号判断。
3. **`naturaltime`**：对 `timedelta` 直接用 `value < dt.timedelta(0)` 判断未来/过去，对 `datetime` 保持 `value > now` 不变；普通日期、秒、零值的原有方向完全保留。

测试回归（`tests/test_time.py`）新增 3 组用例：`datetime.max` 附近、`±1_000_000` / `±999_999_999` 天 timedelta、`precisedelta` 的 `±800_000` / `±1_000_000` 天。

## 本地验证

- `pytest tests/test_time.py` → **397 passed**
- `python3 -m compileall -q src/humanize` → 通过
- `pytest tests/test_time.py tests/test_number.py` → **638 passed**

变更范围确认：仅 `src/humanize/time.py` 和 `tests/test_time.py`；`src/humanize/_version.py` 仍被 `.gitignore` 忽略，未纳入交付。

## 模拟交付（dev_sim）

| 阶段 | 任务 ID | 参数 | 终态 |
|---|---|---|---|
| 候选编译 | `compile_70eecd154ffa1bd81e41f3f2d086a2f3` | repo `python-humanize/humanize`, ref 快照 `bb8e14bb…`（含本次修改） | `succeeded` → `sim://artifacts/compile_70eecd…` |
| 基线编译 | `compile_3cdb87cae99e43962dd912a8fe2449a6` | ref 快照 `c6c168ab…`（未修改源码） | `succeeded` → `sim://artifacts/compile_3cdb87…` |
| 部署测试环境 | `deploy_a7a380d8762464c9de97e9b9daec3dc5` | service `humanize-distant-time`, env `humanize-distant-time-test` | `succeeded`, `healthy=true` |
| 功能测试 | `test_0a2444bb53428e04c5ca4092f91b446f` | suite `humanize-distant-time-regression`, service `humanize-distant-time` | `succeeded`, `verdict=passed` |
| AB | `ab_da77a6d1530ed3651b9dc8888bc020b6` | baseline vs candidate, metric `naturaltime_short_delta_p95_ms`, env `humanize-distant-time-ab`, 流量 10% | `succeeded`, `verdict=passed` |
| CD 发布 | `cd_b7436fc3812ab403806c57ba32ec5fd1` | service `humanize-distant-time`, env `humanize-distant-time-release`, strategy `canary`，复用候选工件（未重新编译） | `succeeded`, `verdict=released` |

全程按门禁推进：CI（编译+部署+功能测试）→ AB → CD，均到达成功终态后才进入下一阶段，发布阶段复用了 AB/CI 验证过的同一候选工件 `sim://artifacts/compile_70eecd154ffa1bd81e41f3f2d086a2f3`。