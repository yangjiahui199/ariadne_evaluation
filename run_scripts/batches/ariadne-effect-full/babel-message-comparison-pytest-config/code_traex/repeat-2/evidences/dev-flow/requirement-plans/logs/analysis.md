# requirement_plan 分析与自检记录

时间：2026-11-26T16:41:01Z
plan_action: created（首次创建，无既有 plan.json）

## 1. 输入

- task 为首次完整需求：修复 Babel Message 与其他类型比较。无 task_ref/prepared_ref/checkpoint_ref。
- input schema（object、required=[task]、additionalProperties=false）满足。

## 2. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true、
  cli.snapshot_supported=true、codex/claude-code/traex 三处 skill installed=true。前置通过，不重复现场检查。

## 3. 需求分析

- 定位缺陷：`babel/messages/catalog.py` Message.__cmp__ 内 `values_to_compare` 无条件访问
  `obj.id`/`obj.context`；六个富比较方法直接委托 `__cmp__`，导致对非 Message 抛 AttributeError。
- 现场复现：`Message('foo') == None` 抛 `AttributeError: 'NoneType' object has no attribute 'id'`；
  对 int/str/list 同样抛出；六个比较入口全部受影响。
- 修复方向：六个比较入口对非 Message 返回 `NotImplemented`，交由 Python 反射/回退协议处理。
  `isinstance(other, Message)` 对子类仍为真，满足“子类按 Message 语义”；Message↔Message 路径不变。

## 4. 计划落地

- 已写入 plan.json（requirements/acceptance/todos/dependencies/delivery/constraints）与 plan.md。
- 需求 REQ-1..REQ-7、验收 AC-1..AC-9、TODO-1..TODO-7，依赖链闭合。

## 5. 五项门禁

- requirements_complete：通过（任务各要点均映射）。
- acceptance_traceable：通过（AC 均可回溯到 REQ）。
- todos_traceable：通过（TODO 均带 requirement_ids/acceptance_ids）。
- dependencies_valid：通过（prepare 成功、测试依赖独立安装、CI/AB/CD 顺序正确）。
- policy_preserved：通过（约束完整，含保护路径与测试选择范围）。

## 6. 交付决定

- ab_required=true：任务明确要求 AB 实验（指标/环境/流量已指定）。
- cd_required=true：任务明确要求发布（canary 到 release 环境）。

## 7. 结论

五项门禁全部通过，写 result.json conclusion=succeeded。
