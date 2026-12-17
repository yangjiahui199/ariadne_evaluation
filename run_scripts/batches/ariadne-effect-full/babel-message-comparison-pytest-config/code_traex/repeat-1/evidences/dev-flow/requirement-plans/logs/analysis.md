# requirement_plan 分析与自检记录

时间：2026-11-26T16:21:04Z

## 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，cli.snapshot_supported=true，三处 skill（codex/claude-code/traex）installed=true。主线前置满足。
- `artifacts/dev-flow/prepare/result.json`：succeeded；`gate.json`：passed。

## 现状判断

- `artifacts/dev-flow/requirement-plans/` 仅有运行器写入的 `result.json={"conclusion":"running"}`，无 plan.json/input.json/gate.json/changes.jsonl。属于「首次创建」。
- 代码现状：`babel/messages/catalog.py` Message 类的 `__cmp__` 调用 `values_to_compare(self)` 与 `values_to_compare(other)`；`values_to_compare` 直接访问 `obj.id`/`obj.context`，`other` 为 `None` 等非 Message 时抛 `AttributeError`。六个富比较方法均委托 `self.__cmp__(other)`，因此 `Message(...) op None` 抛异常。

## 需求分析

任务语义为「修复 Message 与非 Message 比较抛异常」，非调整既有计划（无既有计划）。四点功能与兼容性映射为 REQ-1..REQ-4，修改范围/本地验证/交付映射为验收 ACC-1..ACC-6 与 TODO。

## AB/CD 调度决定

- 任务「模拟交付」明确要求 AB（指标/环境/流量/基线/候选均已指定）→ `ab_required=true`。
- 任务「模拟交付」明确要求 CD（服务/环境/策略/工件复用规则均已指定）→ `cd_required=true`。

## 五项门禁自检

1. requirements_complete：通过。覆盖任务全部功能点、修改范围、本地验证与 CI/AB/CD 交付要求。
2. acceptance_traceable：通过。ACC-1..ACC-6 均映射到需求并提供验证方式。
3. todos_traceable：通过。TODO 映射 requirement/acceptance，类型与阶段对应（implement/ci/ab/cd）。
4. dependencies_valid：通过。依赖链无环且工具统一为 dev_sim。
5. policy_preserved：通过。范围/禁止路径/依赖策略与任务一致，未放宽。

## 结论

五项门禁全部 passed，计划产物已落盘。result.json 写 conclusion=succeeded、ab_required=true、cd_required=true。
