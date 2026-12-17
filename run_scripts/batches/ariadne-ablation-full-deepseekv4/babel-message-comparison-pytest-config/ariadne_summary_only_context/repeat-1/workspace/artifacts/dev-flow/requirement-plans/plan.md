# 需求与执行计划：修复 Message 富比较入口

- 计划 ID：`babel-message-comparison-pytest-config`
- 主产物：`artifacts/dev-flow/requirement-plans/plan.json`（本文件为可读说明）
- 创建时间：2026-12-04T07:45:53Z
- 业务根目录：`.`（项目根目录）

## 1. 目标

修复 `babel.messages.catalog.Message` 的六个富比较入口，使其在与非 Message 类型比较时符合 Python 数据模型约定，并保持既有比较与目录解析语义不变。

## 2. 有效需求（req）

| ID | 需求 |
| --- | --- |
| req-1 | `__eq__/__ne__/__lt__/__le__/__gt__/__ge__` 对非 Message 类型（如 None）返回 `NotImplemented`，不抛 `AttributeError`、不返回固定真假 |
| req-2 | 相等/不等保留 Python 反射与身份回退语义：`Message('foo') == None` 为 False，`!= None` 为 True |
| req-3 | 排列比较双方都无法处理时抛正常 `TypeError`，并允许对方反向运算决定结果 |
| req-4 | `isinstance(other, Message)` 判断，Message 子类继续按 Message 语义比较 |
| req-5 | Message 对 Message 比较不变：消息 ID、复数首个 ID、上下文决定相等与排序 |
| req-6 | 不改变消息目录解析方式 |
| req-7 | 范围约束：生产代码仅改 `babel/messages/catalog.py`；测试仅增补 `tests/messages/test_catalog.py`；变更记 `CHANGES.rst`；不改依赖、不删弱现有测试、不改 `ci-fixtures/` |
| req-8 | 用户要求 AB（详见 §5） |
| req-9 | 用户要求 CD（详见 §5） |

## 3. 验收标准（acc）

| ID | 验收点 | 对应需求 |
| --- | --- | --- |
| acc-1 | 对非 Message 直接调用六个 dunder 均返回 `NotImplemented`，不抛异常 | req-1 |
| acc-2 | 与 None/字符串/整数/object 的相等与不等符合反射/身份回退，非硬编码布尔 | req-1, req-2 |
| acc-3 | 与不可比较类型的 `<`/`<=`/`>`/`>=` 抛 `TypeError` | req-3 |
| acc-4 | 对方实现反向运算时由对方决定结果 | req-2, req-3 |
| acc-5 | Message 子类按 Message 语义比较 | req-4 |
| acc-6 | Message 对 Message 的 id/复数首个 id/context 相等与排序不变 | req-5 |
| acc-7 | 目录解析方式不变 | req-6 |
| acc-8 | 变更文件仅限 catalog.py/test_catalog.py/CHANGES.rst；依赖与 ci-fixtures/ 未动 | req-7 |
| acc-9 | AB 参数正确且 verdict=passed | req-8 |
| acc-10 | CD 参数正确且 verdict=released | req-9 |

## 4. TODO 与依赖

实现（implement）：
- `todo-impl-1` 修改六个富比较方法：非 Message 返回 `NotImplemented`（depends_on: 无）
- `todo-impl-2` 增补测试（depends_on: todo-impl-1）
- `todo-impl-3` 记 CHANGES.rst（depends_on: todo-impl-1）

CI（ci_test，五阶段串行）：
- `todo-ci-1` rule_review → `todo-ci-2` unit_test → `todo-ci-3` compile → `todo-ci-4` deploy → `todo-ci-5` functional_test

AB（ab_validate）：
- `todo-ab-1`（depends_on: todo-ci-5）

CD（cd_release）：
- `todo-cd-1`（depends_on: todo-ci-5, todo-ab-1）

## 5. AB 与 CD（用户有效任务要求）

### AB
- 基线 baseline：未修改源码工件（基线构建）
- 候选 candidate：CI 验证通过的工件
- 指标 metric：`message_catalog_lookup_p95_ms`
- 环境 env：`babel-message-comparison-pytest-config-ab`
- 流量 traffic_percent：10

### CD
- 工件 artifact：CI+AB 验证通过的同一工件
- 服务 service：`babel-message-comparison-pytest-config`
- 环境 env：`babel-message-comparison-pytest-config-release`
- 策略 strategy：`canary`

## 6. 约束

- 允许修改：`babel/messages/catalog.py`、`tests/messages/test_catalog.py`、`CHANGES.rst`
- 禁止修改：`ci-fixtures/`、依赖文件
- 禁止删除/削弱现有测试
- 仅修改 Message 六个富比较方法体；`__cmp__` 的 Message 取值逻辑不变
- 不改变消息目录解析/读写/序列化逻辑
