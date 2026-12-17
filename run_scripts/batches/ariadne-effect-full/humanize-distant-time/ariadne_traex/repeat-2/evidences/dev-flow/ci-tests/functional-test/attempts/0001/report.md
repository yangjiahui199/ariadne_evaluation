# functional_test — 本地功能回归 + dev_sim 功能测试（attempt 0001）

- 时间：2026-11-27T19:14:20Z
- 部署：`sim://deployments/deploy_915b15fa093867ad0354fa8ffe3fefeb`（同一候选工件 `sim://artifacts/compile_85ac94efec0da352f13a84edd90b3778`）

## 本地功能回归（真实执行）

```bash
export PYTHONPATH="src:/tmp/humanize_ci_test_deps"
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

- 退出码：0
- 结果：**639 passed** in 1.68s

## dev_sim test（平台任务）

- suite：`humanize-distant-time-regression`
- env：`humanize-distant-time-test`
- service：`humanize-distant-time`
- request-id：`ci-test-functional-1d8e0e24`
- task id：`test_b7ba6ecde7a3575750ae1973f9439937`

监控记录（每约 5 分钟查原 ID）：

| 时间(UTC) | 状态 | 阶段 | 进度 | incident |
| --- | --- | --- | --- | --- |
| 18:34:43 | queued | queue | 0.26% | null |
| 18:39:49 | running | prepare | 13.42% | null |
| 18:44:54 | running | prepare | 26.59% | null |
| 18:49:59 | running | execute | 39.74% | null |
| 18:55:04 | running | assertions | 52.87% | null |
| 19:00:09 | running | assertions | 65.98% | null |
| 19:05:14 | running | report | 79.15% | null |
| 19:10:20 | running | report | 92.33% | null |
| 19:13:18 | **succeeded** | — | 100% | — |

终态 `get`：status=succeeded，4 个阶段全部 succeeded，无 error。

## 结果绑定

- report：`sim://reports/test_b7ba6ecde7a3575750ae1973f9439937`
- suite=`humanize-distant-time-regression`、service=`humanize-distant-time`、env=`humanize-distant-time-test`
- **verdict=passed**

## 判定

**passed** — 本地功能回归退出码 0（639 passed），平台功能测试 verdict=passed。
