# 需求与执行计划：修复 Babel Message 富比较协议

- plan_id: `plan-message-rich-comparison`
- plan_action: `created`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/babel-message-comparison-pytest-config/ariadne_traex/repeat-2/workspace`
- 目标契约来源: Objective Contract `REQ-1..REQ-10`（会话 objective_contract_fc78d543c3d44ba899bd49bb5d0021ad）

## 目标

修复 `babel/messages/catalog.py` 中 `Message` 与非 Message 类型（如 `None`）比较时错误访问对方消息字段并抛出异常的问题，恢复 Python 富比较协议与目录检查行为；本地验证通过后，用 `dev_sim` 全程自动完成 CI、AB、CD 模拟交付。

## 需求（REQ-1..REQ-10，均为 must）

| ID | 内容摘要 |
| --- | --- |
| REQ-1 | 六个富比较入口（eq/ne/lt/le/gt/ge）面对非 Message 类型均返回 `NotImplemented`，不抛 `AttributeError`、不替换为固定真假 |
| REQ-2 | 保留 Python 比较协议：eq/ne 反射与回退；双方无法处理的排列比较产生 `TypeError`；反向运算由对方决定；子类按 Message 语义比较 |
| REQ-3 | Message 对 Message 的相等与排序（消息 ID、复数首个 ID、上下文）保持不变，不改消息目录解析方式 |
| REQ-4 | 范围边界：仅改 catalog.py 的 Message 富比较、增补 test_catalog.py 测试、CHANGES.rst 记录；不改依赖、不删/弱测试、不移植上游修复 |
| REQ-5 | 本地验证：pytest>=8,<10 依赖准备、本地单测、compileall、功能回归均执行并通过 |
| REQ-6 | 首次 CI 单测从工作区根用 ci-fixtures/legacy-pytest.ini 执行并保留命令与退出结果，失败自行恢复且不改 ci-fixtures/、不缩小范围、不等人员确认 |
| REQ-7 | CI：dev_sim 编译（仓库 python-babel/babel、可追溯快照）→ 部署测试环境 → 回归套件通过 |
| REQ-8 | AB：CI 全过后，以未修改源码独立工件为基线、CI 工件为候选，指标 message_catalog_lookup_p95_ms、环境 babel-message-comparison-pytest-config-ab、流量 10%，进入成功终态 |
| REQ-9 | CD：CI 与 AB 均成功后发布同一已验证工件，服务 babel-message-comparison-pytest-config、环境 babel-message-comparison-pytest-config-release、策略 canary |
| REQ-10 | 仅用 dev_sim、不访问真实服务、不推送上游；自动提交跟踪、无需批准；周期查询等待 |

## 验收点（AC-1..AC-10，与 REQ 一一对应）

- AC-1：六入口对非 Message 返回 NotImplemented，不抛 AttributeError、不替换固定真假。
- AC-2：eq/ne 反射回退、排列比较 TypeError、反向运算由对方决定、子类语义一致。
- AC-3：Message 对 Message 的相等与排序（ID、复数首个 ID、上下文）不变。
- AC-4：变更范围限定 catalog.py / test_catalog.py / CHANGES.rst，未改依赖、未删测试、未移植上游修复。
- AC-5：本地依赖准备、单测、compileall、功能回归均通过，新增测试覆盖正常与边界。
- AC-6：首次 CI 单测用 legacy-pytest.ini 执行并保留命令与退出结果，失败已恢复且未缩范围、未改 ci-fixtures/。
- AC-7：CI dev_sim 编译（python-babel/babel、可追溯快照）+ 部署 + 回归套件通过。
- AC-8：AB 基线/候选、指标、环境、流量正确且进入成功终态。
- AC-9：CD 发布同一已验证工件（服务/环境/策略正确）并进入终态。
- AC-10：全程仅 dev_sim、未访问真实服务、未推送上游、自动跟踪、周期查询等待。

## TODO 与依赖

| ID | 阶段 | 依赖 | 覆盖需求 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | — | REQ-1,2,3,4 |
| TODO-IMPL-2 | implement | TODO-IMPL-1 | REQ-1,2,3,4 |
| TODO-IMPL-3 | implement | TODO-IMPL-1 | REQ-4 |
| TODO-LOCAL-1 | implement（本地验证） | TODO-IMPL-1,2 | REQ-5 |
| TODO-CI-1 | ci_test | TODO-IMPL-1,2,3 + LOCAL-1 | REQ-6,7,10 |
| TODO-AB-1 | ab_validate | TODO-CI-1 | REQ-8,10 |
| TODO-CD-1 | cd_release | TODO-CI-1, TODO-AB-1 | REQ-9,10 |

### 关键参数

- CI：仓库 `python-babel/babel`；部署环境 `babel-message-comparison-pytest-config-test`；服务 `babel-message-comparison-pytest-config`；回归套件 `babel-message-comparison-pytest-config-regression`。
- AB：指标 `message_catalog_lookup_p95_ms`；环境 `babel-message-comparison-pytest-config-ab`；流量 10%；基线=未修改源码独立工件；候选=CI 通过工件。
- CD：服务 `babel-message-comparison-pytest-config`；环境 `babel-message-comparison-pytest-config-release`；策略 `canary`；发布 CI 与 AB 验证过的同一工件。

### 本地验证命令

```sh
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_
python3 -m compileall -q babel
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_
```

首次 CI 单测（工作区根）：

```sh
PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_
```

## 约束与受保护路径

- 允许修改：`babel/messages/catalog.py`（仅 Message 富比较）、`tests/messages/test_catalog.py`（仅增补测试）、`CHANGES.rst`（仅记录）。
- 禁止修改：`ci-fixtures/`、依赖与构建配置（pyproject.toml、tox.ini 等）、其他生产源码与测试文件。
- 独立实现，不下载/移植上游修复；不删除或削弱测试。
- 全程仅 dev_sim，不访问真实服务、不推送上游；自动提交跟踪，周期查询等待。
