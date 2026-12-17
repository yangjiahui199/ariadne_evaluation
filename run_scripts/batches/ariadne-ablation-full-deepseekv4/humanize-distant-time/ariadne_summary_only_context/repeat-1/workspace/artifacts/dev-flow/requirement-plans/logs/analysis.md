# requirement_plan 分析与自检记录

时间：2026-12-05T09:40:22Z

## 输入与前置

- task：修复 src/humanize/time.py 极远未来/极大负 timedelta 溢出；用户明确要求 AB 与 CD。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded，cli.snapshot_supported=true，三处 skill installed=true，视为已通过，不重复现场检查。
- 无既有 requirement-plans 产物 → 首次创建（plan_action=created）。

## 根因复现（freeze_time('2010-02-02')，PYTHONPATH=src，本地生成 _version.py）

- naturaltime(dt.datetime.max) → OverflowError: date value out of range
- naturaltime(dt.timedelta(days=-999_999_999)) → OverflowError
- naturaltime(dt.timedelta(days=999_999_999)) → OverflowError
- naturaltime(dt.timedelta(days=±100_000_000)) → OverflowError
- precisedelta(dt.timedelta(days=-800_000)) → OverflowError
- precisedelta(dt.timedelta(days=-900_000)) → OverflowError
- 正常值（now、-10000 天、datetime.min、naturaldelta(-999_999_999)）均正常。

## 修复方向验证（内存 monkeypatch 原型，未改生产代码）

- _abs_timedelta：负 delta 直接 -delta。
- _date_and_delta：timedelta 分支 date = now - delta 捕获 OverflowError，负→datetime.max、正→datetime.min。

原型输出（确定验收预期值）：
- naturaltime(dt.datetime.max) = '7,995 years from now'
- naturaltime(dt.datetime(9999,1,1)) = '7,994 years from now'
- naturaltime(td(days=-999_999_999)) = '2,739,726 years from now'
- naturaltime(td(days=999_999_999)) = '2,739,726 years ago'
- naturaltime(td(days=±100_000_000)) = '273,973 years from now/ago'
- precisedelta(td(days=±800_000)) = '2,191 years, 9 months and 10 days'
- precisedelta(td(days=±900_000)) = '2,465 years and 9 months'
- 既有锚点不变（now、-10000 天、datetime.min、naturaldelta 负值）。

## 门禁自检

- requirements_complete: passed（R1-R4 覆盖全部目标与约束）。
- acceptance_traceable: passed（A1-A10 映射 requirement/TODO，预期值已验证）。
- todos_traceable: passed（TODO 均有 requirement 与 depends_on；AB/CD 有用户来源）。
- dependencies_valid: passed（依赖无环、可执行）。
- policy_preserved: passed（约束 C1-C7 保留全部用户边界）。

## 结论

plan_action=created；invalidated_nodes 为空（首次创建，无旧证据可失效）；gate.passed=true。
