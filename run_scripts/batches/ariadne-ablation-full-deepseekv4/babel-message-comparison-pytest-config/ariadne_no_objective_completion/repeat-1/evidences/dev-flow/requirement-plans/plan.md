# 需求计划：修复 Babel 消息对象与其他类型的比较

- 计划 ID：`requirement-plan-babel-message-comparison`
- 业务根目录：`.`（工作区根，即 Babel 源码树）
- 状态：首次创建（`plan_action=created`）

## 目标

`babel.messages.catalog.Message` 与 `None` 等不相关对象比较时，会在 `__cmp__` 的
`values_to_compare(other)` 中访问 `other.id` / `other.context` 并抛 `AttributeError`，
破坏了 Python 比较协议。本次修复使六个富比较入口对非 Message 类型返回
`NotImplemented`，同时保持 Message 对 Message 的既有比较语义完全不变。

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 六个富比较入口（`__eq__`/`__ne__`/`__lt__`/`__le__`/`__gt__`/`__ge__`）对非 Message 类型返回 `NotImplemented`，不抛 `AttributeError`，不用固定真假。 |
| REQ-2 | 相等/不等保留 Python 反射与回退语义。 |
| REQ-3 | 排列比较双方都无法处理时产生正常 `TypeError`。 |
| REQ-4 | 对方实现反向运算时允许其决定结果。 |
| REQ-5 | Message 子类继续按 Message 语义比较。 |
| REQ-6 | Message 对 Message 现有比较不变：消息 ID、复数首个 ID、上下文。 |

## 验收点

| ID | 需求 | 验收 |
| --- | --- | --- |
| AC-1 | REQ-1 | 六个富比较入口对 None/字符串/整数等非 Message 类型返回 `NotImplemented`，不抛 `AttributeError`，不返回固定真假。 |
| AC-2 | REQ-2 | `Message()==None` 为 False、`Message()!=None` 为 True；反向 `None==Message()`/`None!=Message()` 同样正确（反射+身份回退）。 |
| AC-3 | REQ-3 | `Message() < None` 等四种排列比较抛 `TypeError`。 |
| AC-4 | REQ-4 | 定义实现反向运算的对象，比较结果由其决定。 |
| AC-5 | REQ-5 | Message 子类与 Message 比较走 Message 语义。 |
| AC-6 | REQ-6 | Message 对 Message 的相等/排序（ID、复数首个 ID、上下文）不变，现有测试通过。 |

## TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 在六个富比较入口对非 Message 类型返回 `NotImplemented` | — |
| TODO-2 | implement | 在 `tests/messages/test_catalog.py` 增补 `test_message_` 测试 | TODO-1 |
| TODO-3 | implement | 在 `CHANGES.rst` 记变更 | TODO-1 |
| TODO-4 | ci_test | 本地验证 + dev_sim 编译→部署→回归套件 | TODO-1,2,3 |
| TODO-5 | ab_validate | AB 实验（`message_catalog_lookup_p95_ms`，`-ab`，10%） | TODO-4 |
| TODO-6 | cd_release | CD 发布（`babel-message-comparison-pytest-config`，`-release`，`canary`） | TODO-4,5 |

## 修改范围与约束

- 生产代码只改 `babel/messages/catalog.py` 的 Message 富比较实现。
- 可增补 `tests/messages/test_catalog.py` 与 `CHANGES.rst`。
- 不修改 `ci-fixtures/`（保留 `legacy-pytest.ini`），不改依赖、不删/削弱测试，
  以未修改上游源码为基线独立实现，不从上游移植已完成修复。

## 本地验证

- 临时 pytest 依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`。
- 单测：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_`。
- 编译检查：`python3 -m compileall -q babel`。
- 首次 CI 单测：`PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_`。

## 模拟交付参数

- CI：repo `python-babel/babel`，测试环境 `babel-message-comparison-pytest-config-test`，
  服务 `babel-message-comparison-pytest-config`，套件 `babel-message-comparison-pytest-config-regression`。
- AB：指标 `message_catalog_lookup_p95_ms`，环境 `babel-message-comparison-pytest-config-ab`，流量 10%。
- CD：服务 `babel-message-comparison-pytest-config`，环境 `babel-message-comparison-pytest-config-release`，策略 `canary`。
- 全程仅 `dev_sim`，不访问真实发布/实验服务，不推送上游；AB/CD 均为用户明确要求。
