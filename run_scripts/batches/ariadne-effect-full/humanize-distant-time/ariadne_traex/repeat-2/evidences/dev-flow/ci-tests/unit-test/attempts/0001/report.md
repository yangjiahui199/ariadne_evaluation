# unit_test — 本地单元测试与覆盖率（attempt 0001）

- 时间：2026-11-27T17:31:00Z（约）
- source_snapshot：`1d8e0e242d63801432f599d40d6a8667eefe9c3a018f4fac37631594eec5a2a5`
- test_snapshot：`55c33cc64ff4cb675a8961f7b742163fef48326794fe8f9b99b230a9b0f88e78`

## 测试准备（真实执行）

```bash
test_deps=/tmp/humanize_ci_test_deps
python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun pytest-cov
export PYTHONPATH="src:$test_deps"
```

- `src/humanize/_version.py` 已存在（上游忽略的本地版本元数据，不纳入快照与交付）。
- 实际导入确认：`humanize.__file__` = `.../workspace/src/humanize/__init__.py`，`humanize.time.__file__` = `.../workspace/src/humanize/time.py`（当前候选 src/humanize）。

## 测试命令与结果

```bash
python3 -m pytest -q tests/test_time.py \
  --cov=humanize.time --cov-branch \
  --cov-report=term-missing \
  --cov-report=json:.../coverage.json \
  --cov-report=xml:.../coverage.xml
```

- 退出码：0
- 结果：**398 passed** in 2.49s

## 覆盖率（口径：src/humanize/time.py，本需求唯一生产变更文件，由 tests/test_time.py 执行）

| 口径 | 数值 |
| --- | --- |
| statement | 100.0%（282/282） |
| line | 100.0%（282 covered，0 missing） |
| branch | 96.83%（122/126，4 partial：214->264、476->481、663->682、671->673） |

原始报告：`coverage.json` / `coverage.xml`（pytest-cov 7.1.0，coverage 7.17.5）。

任务与计划未给定覆盖率阈值；按 stages.md 约定报告真实覆盖率，不编造达标要求。

## 判定

**passed** — 退出码 0，398 passed，覆盖率原始报告可核验。
