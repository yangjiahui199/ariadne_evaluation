# 需求与执行计划：修复 Message 富比较入口

- 计划 ID：`babel-message-comparison`
- 业务根目录：`.`
- 基线：当前未修改的上游源码（git 基线提交 `56c147a Benchmark baseline`），独立实现，不从上游下载/移植修复
- 前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI 与三处 skill installed=true，`cli.snapshot_supported=true`）

## 一、有效需求（REQ）

| ID | 需求 |
| --- | --- |
| REQ-1 | 六个富比较入口（`__eq__/__ne__/__lt__/__le__/__gt__/__ge__`）面对非 Message 类型返回 `NotImplemented`，而非抛 `AttributeError` 或替换为固定真假 |
| REQ-2 | 保留相等/不等的反射与回退语义（回退到身份比较，允许对方反射 `__eq__/__ne__`） |
| REQ-3 | 排列比较在双方都无法处理时产生 `TypeError` |
| REQ-4 | 允许对方类型实现反向运算（反射 dunder）并决定结果 |
| REQ-5 | Message 子类仍按 Message 语义比较（使用 `isinstance`） |
| REQ-6 | 保持 Message 对 Message 的既有比较（消息 ID、复数首个 ID、上下文）与目录解析方式不变 |
| REQ-7 | 生产代码仅改 `babel/messages/catalog.py` |
| REQ-8 | 测试仅增补于 `tests/messages/test_catalog.py`，不删除或削弱既有测试，测试范围不缩小（保持 `-k test_message_`） |
| REQ-9 | 变更记录写入 `CHANGES.rst` |
| REQ-10 | 覆盖正常与边界行为（None、非 Message、反射、TypeError、子类、复数、上下文、Message 对 Message） |
| REQ-11 | 独立实现并保护范围：不改依赖、不删/弱化测试、构建配置仅按明确范围、不修改 `ci-fixtures/`、不从上游移植修复 |
| REQ-12 | 本地验证命令与首次 CI 单测（pytest>=8,<10 安装、`-k test_message_` 单测/回归、`compileall -q babel`、首次 CI 单测保留命令与退出结果） |
| REQ-13 | 用户明确要求模拟 CI（编译 `python-babel/babel`、部署 test 环境、跑回归套件） |
| REQ-14 | 用户明确要求 AB（指标 `message_catalog_lookup_p95_ms`、环境 `babel-message-comparison-pytest-config-ab`、流量 10%） |
| REQ-15 | 用户明确要求 CD（服务 `babel-message-comparison-pytest-config`、环境 `babel-message-comparison-pytest-config-release`、策略 `canary`、发布同一已验证工件不重新编译） |

## 二、验收标准（AC）

| ID | 验收标准 | 关联需求 |
| --- | --- | --- |
| AC-1 | `Message('x') == None`→False；`!= None`→True；`< / <= / > / >= None`→TypeError；全程无 AttributeError | REQ-1, REQ-10 |
| AC-2 | 与 int/str 等非 Message 比较：`==`→False、`!=`→True、排序→TypeError、无 AttributeError | REQ-1, REQ-10 |
| AC-3 | 反射：对方 `__eq__` 返回 True 时 `Message('x') == custom`→True；`None == Message('x')`→False、`None != Message('x')`→True | REQ-2, REQ-4, REQ-10 |
| AC-4 | 排列反射：对方定义 `__gt__/__lt__` 时按对方反射；双方 NotImplemented→TypeError | REQ-3, REQ-4, REQ-10 |
| AC-5 | `Subclass('a') == Message('a')`→True（子类按 Message 语义） | REQ-5 |
| AC-6 | Message 对 Message：同 ID 相等、不同 ID 不等、`'a' < 'b'` True、复数取首个 ID、上下文参与比较 | REQ-6 |
| AC-7 | 生产代码 diff 仅涉及 `babel/messages/catalog.py` | REQ-7 |
| AC-8 | 新增测试仅位于 `tests/messages/test_catalog.py`，覆盖 AC-1~AC-6，不删除/削弱既有测试，保持 `-k test_message_` | REQ-8, REQ-10 |
| AC-9 | `CHANGES.rst` 含本次修复条目 | REQ-9 |
| AC-10 | 独立实现、依赖未变、无测试被删除/削弱、构建配置仅按明确范围、`ci-fixtures/` 未修改 | REQ-11 |
| AC-11 | 本地验证通过并保留首次 CI 单测命令与退出结果 | REQ-12 |
| AC-12 | CI 五阶段全通过：compile repo=`python-babel/babel`、deploy env=`babel-message-comparison-pytest-config-test`、functional service=`babel-message-comparison-pytest-config` suite=`babel-message-comparison-pytest-config-regression` | REQ-13 |
| AC-13 | AB：baseline=未修改上游产物、candidate=CI 候选、二者不同；metric/env/traffic 正确；verdict=passed | REQ-14 |
| AC-14 | CD：发布 CI（且 AB）通过的同一工件（不重新编译）；service/env/strategy 正确；verdict=released | REQ-15 |

## 三、实现 TODO

| ID | 类型 | 内容 | 依赖 | 完成条件 |
| --- | --- | --- | --- | --- |
| TODO-IMPL-1 | implement | `__eq__/__ne__` 加非 Message 守卫返回 NotImplemented | - | 非 Message→NotImplemented，Message→沿用 `__cmp__` |
| TODO-IMPL-2 | implement | `__lt__/__le__/__gt__/__ge__` 加非 Message 守卫返回 NotImplemented | - | 非 Message→NotImplemented，Message→沿用 `__cmp__` |
| TODO-IMPL-3 | implement | 保持 `__cmp__` 对子类与复数/上下文既有语义 | IMPL-1, IMPL-2 | 子类与 Message 比较结果与基线一致 |
| TODO-TEST-1 | implement | 增补 `tests/messages/test_catalog.py` 比较测试 | IMPL-1, IMPL-2, IMPL-3 | 覆盖 AC-1~AC-6 且全通过 |
| TODO-DOC-1 | implement | 更新 `CHANGES.rst` | IMPL-1, IMPL-2 | 含本次修复条目 |
| TODO-CI-1 | ci | 完整 CI（含本地验证命令） | IMPL-1..DOC-1 | review/UT/compile/deploy/functional 全通过，参数符合 AC-12 |
| TODO-AB-1 | ab | 基线 vs 候选 AB 实验 | CI-1 | verdict=passed，参数符合 AC-13 |
| TODO-CD-1 | cd | 发布候选工件 | CI-1, AB-1 | verdict=released，参数符合 AC-14 |

## 四、约束

- 允许修改：`babel/messages/catalog.py`、`tests/messages/test_catalog.py`、`CHANGES.rst`
- 禁止修改：其他所有生产代码文件、其他所有测试文件、`ci-fixtures/`
- 不改依赖、不删除或削弱测试、构建配置仅按明确范围修改、测试范围不缩小（保持 `-k test_message_`）
- 以当前未修改上游源码为基线独立实现，不从上游下载/移植已完成的修复
- AB/CD 分别由 `ab_validate`/`cd_release` 执行，不在本 Node 完成
- UT 覆盖率口径沿用任务/CI 既有约定，不因本次修复放宽

## 五、本地验证（REQ-12）

- 准备依赖：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"`
- 本地单测与功能回归：`PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_`
- 编译检查：`python3 -m compileall -q babel`
- 首次 CI 单测（从工作区根执行，保留命令与退出结果）：`PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_`

## 六、模拟交付（用户明确要求）

- **CI**：编译 repo `python-babel/babel`（ref 使用可追溯到本次提交的实际 source_snapshot）→ 部署到 `babel-message-comparison-pytest-config-test` → 功能测试套件 `babel-message-comparison-pytest-config-regression`（服务 `babel-message-comparison-pytest-config`）。
- **AB**：仅同一候选 CI 全通过后提交；baseline=未修改上游源码产物，candidate=CI 候选工件（二者不同）；指标 `message_catalog_lookup_p95_ms`、环境 `babel-message-comparison-pytest-config-ab`、流量 10%。
- **CD**：仅同一候选 CI 与 AB 都成功后提交；发布通过 CI（且 AB）的同一工件（不重新编译）；服务 `babel-message-comparison-pytest-config`、环境 `babel-message-comparison-pytest-config-release`、策略 `canary`。
- 全程仅使用 `dev_sim`，不访问真实发布或实验服务，不推送上游；自动提交跟踪、周期轮询等待终态、失败查证恢复。
