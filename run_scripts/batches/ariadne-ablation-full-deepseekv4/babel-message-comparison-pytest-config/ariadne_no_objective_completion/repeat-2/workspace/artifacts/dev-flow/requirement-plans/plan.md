# 需求与执行计划：修复 Babel Message 与其他类型的比较

- plan_id: `babel-message-comparison`
- 状态: active（首次创建）
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/babel-message-comparison-pytest-config/ariadne_no_objective_completion/repeat-2/workspace`

## 问题与目标

`babel.messages.catalog.Message` 的 `__eq__/__ne__/__lt__/__le__/__gt__/__ge__` 全部委托给 `__cmp__`，
而 `__cmp__` 的 `values_to_compare(other)` 会访问 `other.id` 与 `other.context`。当 `other` 是 `None`
或其他非 Message 对象时抛 `AttributeError`（已复现：六个入口对 `None` 均抛
`AttributeError: 'NoneType' object has no attribute 'id'`）。修复目标是让六个富比较入口对非
Message 返回 Python 的 `NotImplemented`，把结果交由 Python 比较协议（反射/回退/TypeError）决定，
并保持 Message 对 Message 的既有相等与排序语义完全不变。

## 有效需求（REQ）

| ID | 内容 |
| --- | --- |
| REQ-1 | 六个富比较入口对非 Message 返回 NotImplemented，不抛 AttributeError，不硬编码真假 |
| REQ-2 | eq/ne 保留反射与回退语义；排列比较双方都无法处理时产生 TypeError |
| REQ-3 | 对方实现反向运算仍可决定结果；Message 子类按 Message 语义比较 |
| REQ-4 | Message 对 Message 比较语义不变（id、复数首个 id、context），不改目录解析 |
| REQ-5 | 修改范围约束（仅 catalog.py 生产改动；可增补 test_catalog.py、CHANGES.rst） |
| REQ-6 | 本地验证要求（pytest>=8,<10、本地单测、compileall、功能回归、首次 legacy-pytest.ini 与恢复策略） |
| REQ-7 | CI 交付（dev_sim compile→deploy→functional） |
| REQ-8 | AB 交付（metric/env/流量 10%，仅 CI 全过后） |
| REQ-9 | CD 交付（canary 发布同一已验证工件，仅 CI+AB 成功后） |

## 验收要点（AC，节选）

- AC-1.1/1.2: 六入口对 None 返回 `NotImplemented`，比较表达式不抛 AttributeError，不硬编码真假。
- AC-2.1/2.2: `Message('x') == None` 为 False、`!= None` 为 True；`Message('a') < 1` 抛 TypeError。
- AC-3.1/3.2: 对方实现 `__gt__` 等反向运算时由其决定结果；Message 子类按 Message 语义比较。
- AC-4.1: Message 对 Message 相等/排序与基线一致，现有 `test_message_*` 全通过。
- AC-5.x: 生产 diff 仅 `babel/messages/catalog.py`；不改依赖、不删/削弱测试、不移植上游修复。
- AC-6.x: 本地三条命令退出码 0；首次 CI 单测用 `-c ci-fixtures/legacy-pytest.ini`，失败按恢复策略自愈。
- AC-7.1: CI 五阶段通过（compile artifact / deploy healthy / test verdict=passed）。
- AC-8.1: AB verdict=passed（metric/env/10% 流量，baseline≠candidate）。
- AC-9.1: CD verdict=released（canary，发布同一 artifact）。

## TODO 与依赖

```text
IMPL-1 (implement)  ──> IMPL-2 (implement) ──┐
IMPL-1 ──> IMPL-3 (implement) ───────────────┤
                                             v
                                        CI-1 (ci_test) ──> AB-1 (ab_validate) ──┐
                                        CI-1 ──────────────────────────────────> CD-1 (cd_release)
```

- IMPL-1: catalog.py 六入口对非 Message 返回 NotImplemented，保留 Message↔Message 语义。
- IMPL-2: test_catalog.py 增补比较测试（正常+边界）。
- IMPL-3: CHANGES.rst 记变更。
- CI-1: 五阶段 CI（先本地命令，再 dev_sim compile/deploy/test）。
- AB-1: AB 实验。
- CD-1: CD 发布。

## 修改范围约束

- 生产代码只改 `babel/messages/catalog.py`；测试增补于 `tests/messages/test_catalog.py`；变更记录于 `CHANGES.rst`。
- 基线为当前未修改源码（git HEAD 64db090），独立实现，不从上游下载/移植修复。
- 不修改依赖、不删除/削弱测试；构建配置只按给定范围修改；`ci-fixtures/` 不修改。
- CI/AB/CD 仅使用 `dev_sim`，不访问真实服务，不推送上游。

## 本地验证

```sh
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10"
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_
python3 -m compileall -q babel
PYTHONPATH=".:$test_deps" python3 -m pytest -q tests/messages/test_catalog.py -k test_message_
# 首次 CI 单测
PYTHONPATH=".:$test_deps" python3 -m pytest -c ci-fixtures/legacy-pytest.ini -q tests/messages/test_catalog.py -k test_message_
```

首次 CI 单测失败后：诊断自愈，保留 `ci-fixtures/legacy-pytest.ini`，用正常项目配置重跑相同消息测试，
不缩小测试选择范围，不修改 `ci-fixtures/`，不等待确认。

## 交付参数

- CI: repo `python-babel/babel`，ref=source_snapshot；deploy env `babel-message-comparison-pytest-config-test`，
  service `babel-message-comparison-pytest-config`；test suite `babel-message-comparison-pytest-config-regression`。
- AB: baseline=未修改源码独立编译工件，candidate=CI 工件；metric `message_catalog_lookup_p95_ms`，
  env `babel-message-comparison-pytest-config-ab`，流量 10%。
- CD: service `babel-message-comparison-pytest-config`，env `babel-message-comparison-pytest-config-release`，
  strategy `canary`，发布同一已验证工件。
