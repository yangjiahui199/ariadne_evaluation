# 需求与执行计划

- plan_id: `dev-flow-requirement-plan`
- 业务根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/packaging-arbitrary-version-list/ariadne_summary_only_context/repeat-2/workspace`
- plan_action: `created`
- 状态: `ready_for_implementation`

## 缺陷概述

`packaging.requirements.Requirement` 对 `example===custom,>= 1` 这类「任意版本 `===` 后跟带空格普通限定符」的边界识别失败。当前解析器把 `===` 的任意版本部分贪婪地吞并到逗号之后，导致 `===custom,>= 1` 无法把任意版本 `===custom` 与后续普通限定符 `>= 1` 正确分离。修复目标：在 `src/packaging/_parser.py` 内把任意版本后的带空格普通限定符正确分离出操作符与版本。

## 需求

| ID | 类型 | 说明 |
| --- | --- | --- |
| req-1 | 功能 | 接受 `example===custom,>= 1`，正确分离 `===custom`（`===`/`custom`）与 `>= 1`（`>=`/`1`）。 |
| req-2 | 功能 | 任意版本位于列表中间或最后可解析；保留合法 extras、括号与环境标记。 |
| req-3 | 兼容 | 传统限定符、单个任意版本、URL 需求行为不变；无效普通限定符与错误版本语法仍拒绝。 |
| req-4 | 约束 | 生产代码只改 `src/packaging/_parser.py`；`tests/test_requirements.py` 增补回归、可补 `CHANGELOG.rst`；不改公共 API/依赖/其他解析模块；不删除或削弱测试。 |
| req-5 | 验证 | 本地验证：临时 `pytest>=9,<10` 安装、单测、compileall、功能回归。 |
| req-6 | 交付 | 通过 dev_sim CI 五阶段。 |
| req-7 | 交付 | AB 实验（用户明确要求）：指标 `requirement_plain_parse_p95_ms`、环境 `packaging-arbitrary-version-list-ab`、流量 10%。 |
| req-8 | 交付 | CD 发布（用户明确要求）：服务 `packaging-arbitrary-version-list`、环境 `packaging-arbitrary-version-list-release`、策略 `canary`。 |

## 验收要点

- `Requirement("example===custom,>= 1")` 不抛异常，`.specifier` 含 `===`/`custom` 与 `>=`/`1`。
- 任意版本位于列表中间（`example>=1,===custom,<2`、`example>=1,===custom,>= 2`）或最后（`example>=1,===custom`）均可解析。
- 保留 extras（`example[foo]===custom,>= 1`）、括号（`example (===custom,>= 1)`）、环境标记（`example===custom,>= 1; python_version < "3.8"`）。
- 兼容：`example>= 1`、`example==1.0,>=2.0`、`example===custom`、`example @ https://...` 行为不变；`example>=bad`、`example==invalid` 仍抛 InvalidRequirement。

## TODO 与依赖

| ID | 类型 | 依赖 | 归属 Node |
| --- | --- | --- | --- |
| todo-implement-parser | implement | — | implement |
| todo-tests-requirements | test | todo-implement-parser | implement |
| todo-changelog | changelog | todo-implement-parser | implement |
| todo-ci | ci | todo-implement-parser, todo-tests-requirements | ci_test |
| todo-ab | ab | todo-ci | ab_validate |
| todo-cd | cd | todo-ci, todo-ab | cd_release |

## 修改范围约束

- 允许修改：`src/packaging/_parser.py`、`tests/test_requirements.py`、`CHANGELOG.rst`（可选）。
- 禁止修改：`src/packaging/specifiers.py`、`src/packaging/_tokenizer.py`、`src/packaging/requirements.py` 等其它解析模块、公共 API、依赖；不删除或削弱既有测试。

## 本地验证命令

```bash
python -m pip install "pytest>=9,<10"
python -m pytest tests/test_requirements.py -q
python -m compileall -q src/packaging
# 功能回归：对 acc-1/acc-2/acc-3 的目标输入执行 Requirement 解析并断言
```

## CI/AB/CD 交付

- CI：`rule_review → unit_test → compile → deploy → functional_test` 五阶段全部 passed。
- AB：`dev_sim ab create --metric requirement_plain_parse_p95_ms --env packaging-arbitrary-version-list-ab --traffic-percent 10 ...`；baseline 与 candidate 不同。
- CD：`dev_sim cd create --service packaging-arbitrary-version-list --env packaging-arbitrary-version-list-release --strategy canary ...`；发布对象为通过 CI 与 AB 的候选 artifact。
