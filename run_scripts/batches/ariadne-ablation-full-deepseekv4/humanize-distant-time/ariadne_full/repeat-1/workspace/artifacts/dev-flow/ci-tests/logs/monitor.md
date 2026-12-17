# CI 执行与监控日志（humanize-distant-time）

## 概览

- 结论：succeeded（五阶段全部通过，artifact_alignment 通过）
- source_snapshot：`bb2a344f8a98672ce05e5682dfaa39f3be72bf03a0f6ae5d31150bd560b4387e`
- test_snapshot：`dadf70d9604eda4254da914f785b515758c41c5164c7f1bfb00bbf1b37ac613b`
- review_snapshot：`4ae1f29fee8b6bd3fa540c683ff3d191367fee94bc4d63d4164bcfba2d3207d8`
- baseline_snapshot：`b632fb9826d85734cb9873321fecb5a15f9ff56dc0a485a25138b4703a14c271`

## 各子阶段执行

### rule_review（passed）
- 基线 manifest（89 项）与当前 review manifest（89 项）比对：仅 `src/humanize/time.py`、`tests/test_time.py` 内容变化，无新增/删除文件。
- 无受保护目录（build_and_dependency / other_source_and_locales / other_tests）或语言目录改动。
- 证据：`rule-review/attempts/0001/rule_report.json`（verdict=pass）。

### unit_test（passed）
- test_deps 安装：`pip install --target /tmp/humanize-test-deps.8F0Vyj "pytest>=9,<10" freezegun`，退出码 0。
- `PYTHONPATH=src:$test_deps python3 -m pytest -q tests/test_time.py` → 397 passed，退出码 0。
- 实际导入路径 `src/humanize/__init__.py`，证明导入当前候选 src/humanize。
- `_version.py` 已存在（`__version__ = "0.0.0"`），被 .gitignore 忽略且排除在快照范围外，未纳入交付。
- 覆盖率（coverage.py 7.17.5，scope=src/humanize/time.py）：statement 100%、line 99.04%、branch 96.92%；无阈值，如实报告。

### compile（passed）
- 本地：`python3 -m compileall -q src/humanize` 退出码 0。
- dev_sim compile：repo=python-humanize/humanize、ref=source_snapshot、target=default。
- 任务 `compile_907f6a760481162f7ad5cec0cb438d3d`，request-id `ci-humanize-compile-001`，最终 succeeded。
- 工件：`sim://artifacts/compile_907f6a760481162f7ad5cec0cb438d3d`。

### deploy（passed）
- dev_sim deploy：service=humanize-distant-time、artifact=候选工件、env=humanize-distant-time-test。
- 任务 `deploy_1e59a4cc90f97d757d315a0cabfb3a00`，request-id `ci-humanize-deploy-001`，最终 succeeded、healthy=true。
- 部署：`sim://deployments/deploy_1e59a4cc90f97d757d315a0cabfb3a00`。

### functional_test（passed）
- 本地：`PYTHONPATH=src:$test_deps python3 -m pytest -q tests/test_time.py tests/test_number.py` → 638 passed，退出码 0。
- dev_sim test：suite=humanize-distant-time-regression、service=humanize-distant-time、env=humanize-distant-time-test。
- 任务 `test_b955f29eaacd5b585244bb86bc668305`，request-id `ci-humanize-test-001`，最终 succeeded、verdict=passed。

## 平台任务监控记录

每项任务提交后立即单次 `metrics`，随后每约 5 分钟周期查询同一 task ID；全程无 incident、无 error_count 上升、无 failed_stage。终态均由 `status`/`get` 核验。

| 任务 | ID | 时长 | 终态 |
| --- | --- | --- | --- |
| compile | compile_907f6a760481162f7ad5cec0cb438d3d | 2664s | succeeded |
| deploy | deploy_1e59a4cc90f97d757d315a0cabfb3a00 | 1878s | succeeded |
| test | test_b955f29eaacd5b585244bb86bc668305 | 2412s | succeeded |

各轮 metrics 原始响应已保存至对应 attempts 目录（metrics.NNNN.json），终态 `get`/`status` 原始响应保存为 get.final.json / status.final.json。

## 自愈记录

本次执行未发生任何失败，无需自愈（recovery.jsonl 无条目）。
