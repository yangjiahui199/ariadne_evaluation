# requirement_plan 分析与自检记录

- 时间: 2026-12-04T15:05:32Z
- 结论: created（首次创建计划）

## 1. 输入与前置核验

- 读取 task：修复 `src/humanize/time.py` 中 `naturaltime`/`precisedelta` 极远未来时间溢出，增补 `tests/test_time.py` 回归；要求 AB（naturaltime_short_delta_p95_ms / humanize-distant-time-ab / 10%）与 CD（humanize-distant-time / humanize-distant-time-release / canary）。
- 主线前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。无需 prepare_required。
- 无既有 `artifacts/dev-flow/requirement-plans/` 主计划 → 首次创建。

## 2. 需求与约束分析

- 生产范围：仅 `src/humanize/time.py`。
- 测试范围：仅增补 `tests/test_time.py`，不删除/削弱测试。
- 约束：以未修改上游为基线独立实现、不改构建/依赖、不扩大 datetime 合法范围、仅用 dev_sim、不推送上游、自动提交与 5 分钟周期查询。

## 3. 根因实测（freezegun 冻结 2010-02-02）

- `now - datetime.min` = 733,804 天；`datetime.max - now` = 2,918,254 天。
- `naturaltime(dt.datetime.max)` → `OverflowError: date value out of range`。
- `naturaltime(timedelta(days=-800000))` → `OverflowError`（`_abs_timedelta` 中 `now+delta` 下溢）。
- `naturaltime(timedelta(days=800000))` → `OverflowError`（`_date_and_delta` 中 `now-value` 下溢）。
- `precisedelta(timedelta(days=-800000))` 与 `precisedelta(timedelta(days=800000))` → `OverflowError`。
- `precisedelta(timedelta(days=±400000))` → 正常输出，作为数十万天量级边界参照。

## 4. 五项门禁自检

- requirements_complete：REQ-1~REQ-4 覆盖全部需求。
- acceptance_traceable：ACC-1~ACC-7 全部映射到 REQ。
- todos_traceable：TODO-IMPL-1/2、TODO-CI-1、TODO-AB-1、TODO-CD-1 均有稳定 ID、归属、依赖与完成条件。
- dependencies_valid：无环，AB/CD 仅因用户要求生成，CD 依赖 AB。
- policy_preserved：范围/策略约束完整写入，未放宽。

## 5. 本地验证命令（已记录到 plan）

```bash
mkdir -p "$test_deps"
python3 -m pip install --target "$test_deps" "pytest>=9,<10" freezegun
export PYTHONPATH="src:$test_deps"
printf '__version__ = "0.0.0"\n' > src/humanize/_version.py  # 仅在缺失时生成，忽略交付
python3 -m pytest -q tests/test_time.py
python3 -m compileall -q src/humanize
python3 -m pytest -q tests/test_time.py tests/test_number.py
```

当前环境已具备 pytest 9.2.0 / freezegun 1.5.5；`src/humanize/_version.py` 为本分析过程中生成、已被 `.gitignore` 忽略。
