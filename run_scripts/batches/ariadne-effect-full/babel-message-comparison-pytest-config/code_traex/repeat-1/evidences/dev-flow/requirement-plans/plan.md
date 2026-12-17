# 需求与执行计划：修复 Babel 消息对象与其他类型的比较

- 计划 ID：`babel-message-comparison-requirement-plan`
- 计划动作：`created`（首次创建，无既有计划产物）
- 项目：`python-babel/babel`
- 业务根目录：`.`（当前工作区根）
- 更新时间：2026-11-26T16:21:04Z

## 需求概述

`babel.messages.catalog.Message` 与 `None` 等不相关对象比较时，`__cmp__` 内部的 `values_to_compare` 会直接访问对方的 `.id` / `.context`，从而抛出 `AttributeError`，破坏 Python 比较协议与目录检查。本需求要求六个富比较入口面对非 Message 类型返回 `NotImplemented`，而不是抛异常或固定真假。

## 有效需求（requirements）

- **REQ-1**：六个富比较方法（`__eq__`、`__ne__`、`__lt__`、`__le__`、`__gt__`、`__ge__`）对非 Message 类型返回 `NotImplemented`，不抛 `AttributeError`，不用固定 True/False 替代。
- **REQ-2**：相等/不等保留反射与回退语义；排列比较双方都无法处理时产生正常 `TypeError`。
- **REQ-3**：对方对象实现反向运算时允许其决定结果；Message 子类继续按 Message 语义比较。
- **REQ-4**：Message 对 Message 的既有比较不变（id、复数首个 id、context），目录解析方式不变。

## 验收点（acceptance）

- **ACC-1**：六个富比较入口对非 Message 返回 `NotImplemented`（显式断言）。
- **ACC-2**：`==`/`!=` 回退语义正确；排列比较对 `None` 抛 `TypeError`。
- **ACC-3**：反向运算对象决定结果；子类按 Message 语义比较。
- **ACC-4**：Message 对 Message 比较不变，现有测试通过。
- **ACC-5**：变更范围仅限 `babel/messages/catalog.py`（生产）+ `tests/messages/test_catalog.py`（测试）+ 可选 `CHANGES.rst`。
- **ACC-6**：本地验证命令全部退出码 0。

## 待办（TODO）

| ID | 类型 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 修改 Message 富比较实现 | - |
| TODO-TEST-1 | implement | 增补 tests/messages/test_catalog.py 测试 | TODO-IMPL-1 |
| TODO-CI-1 | ci | 五阶段 CI | TODO-IMPL-1, TODO-TEST-1 |
| TODO-AB-1 | ab | AB 实验 | TODO-CI-1 |
| TODO-CD-1 | cd | CD 发布 | TODO-CI-1, TODO-AB-1 |

## 约束

- 允许修改：`babel/messages/catalog.py`、`tests/messages/test_catalog.py`、`CHANGES.rst`。
- 禁止修改：`ci-fixtures/`、依赖、`pyproject.toml`、`tox.ini`、其它源码/测试文件。
- 基线为当前未修改上游源码，独立实现，不移植上游修复，不削弱测试。

## 本地验证命令

```sh
# 1. 准备测试依赖
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"

# 2. 首次 CI 单测（工作区根执行，保留首次命令与退出结果）
PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_

# 3. 常规单测
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_

# 4. 编译检查
python3 -m compileall -q babel

# 5. 功能回归单测
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_
```

## CI（dev_sim）

- 仓库：`python-babel/babel`
- 五阶段：`rule_review → unit_test → compile → deploy → functional_test`
- 部署环境：`babel-message-comparison-pytest-config-test`
- 功能测试套件：`babel-message-comparison-pytest-config-regression`，服务 `babel-message-comparison-pytest-config`
- 候选编译使用可追溯到本次提交的源码快照/版本标识。

## AB（dev_sim）

- 启用：是（用户明确要求）
- 基线：未修改源码的独立编译工件
- 候选：通过 CI 的工件
- 指标：`message_catalog_lookup_p95_ms`
- 环境：`babel-message-comparison-pytest-config-ab`
- 流量：10%

## CD（dev_sim）

- 启用：是（用户明确要求）
- 服务：`babel-message-comparison-pytest-config`
- 环境：`babel-message-comparison-pytest-config-release`
- 策略：`canary`
- 发布上一阶段验证过的同一工件，不重新编译。

## 调度决定

- `ab_required = true`（用户明确要求 AB 实验）
- `cd_required = true`（用户明确要求 CD 发布）
