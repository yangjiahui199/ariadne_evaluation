# 需求与执行计划：修复 Babel Message 对象与其他类型的比较

- plan_id: `requirement-plan-1`
- plan_action: `created`
- 业务根目录：`.`（workspace 根）
- 更新时间：2026-11-26T16:41:01Z

## 问题

`babel.messages.catalog.Message` 的六个富比较方法直接调用 `self.__cmp__(other)`，
`__cmp__` 内层 `values_to_compare` 无条件访问 `obj.id` / `obj.context`。当 `other`
为 `None`、`int`、`str`、`list` 等非 `Message` 对象时，会抛出 `AttributeError`，
破坏 Python 比较协议与目录成员检查。已现场复现（见 logs）。

## 需求

- REQ-1：`__eq__/__ne__/__lt__/__le__/__gt__/__ge__` 对非 `Message` 返回 `NotImplemented`，
  不抛 `AttributeError`，不用固定真假替换。
- REQ-2：`==`/`!=` 保留反射与回退语义；排序比较双方无法处理时产生正常 `TypeError`。
- REQ-3：对方实现反射运算时允许其决定结果；`Message` 子类继续按 `Message` 语义比较。
- REQ-4：`Message` 对 `Message` 的相等与排序（msgid、复数首个 ID、context）保持不变。
- REQ-5：修改范围与基线约束（仅 catalog.py 富比较实现；可增补测试与 CHANGES.rst；独立实现）。
- REQ-6：本地验证（pip --target 安装 pytest、首次 ci-fixtures 单测、正常配置单测、compileall、回归）。
- REQ-7：模拟交付 CI/AB/CD，仅 `dev_sim`。

## 验收要点

- 六入口对 `None`/`int`/`str`/`list` 均返回 `NotImplemented`，无异常。
- `Message('foo') == None` 为 `False`、`!= None` 为 `True`；`in` 目录判断不崩溃；`< 3` 抛 `TypeError`。
- 反射对象可决定结果；子类按 `Message` 语义。
- Message↔Message 结果不变。
- 变更范围受限、不删除/削弱测试、不改 ci-fixtures 与编排器。
- compileall 通过、`-k test_message_` 单测通过、新增测试覆盖正常与边界。
- CI/AB/CD 均进入成功终态。

## 任务分解

- TODO-1：六个比较方法加 `isinstance(other, Message)` 守卫，返回 `NotImplemented`。
- TODO-2：`tests/messages/test_catalog.py` 增补比较正常与边界测试。
- TODO-3：`CHANGES.rst` 记变更。
- TODO-4：本地验证（首次 ci-fixtures 单测 + 正常配置单测 + compileall + 回归）。
- TODO-5：CI 模拟（dev_sim 编译、部署测试环境、功能测试）。
- TODO-6：AB 模拟（指标 `message_catalog_lookup_p95_ms`、环境 `babel-message-comparison-pytest-config-ab`、流量 10%）。
- TODO-7：CD 模拟（canary 发布到 `babel-message-comparison-pytest-config-release`，复用已验证工件）。

依赖链：TODO-1/2 → TODO-4 → TODO-5 → TODO-6 → TODO-7。

## 交付决定

- `ab_required`: true（任务明确要求 AB 实验）。
- `cd_required`: true（任务明确要求发布）。

## 约束

生产代码只改 `babel/messages/catalog.py` 的 Message 富比较实现；可改
`tests/messages/test_catalog.py` 与 `CHANGES.rst`。基线为未修改上游源码，独立实现。
不改依赖、不删除/削弱测试、不改 `ci-fixtures/`、编排器、Node 定义与平台配置。
全程仅 `dev_sim`，不访问真实服务、不推送上游。
