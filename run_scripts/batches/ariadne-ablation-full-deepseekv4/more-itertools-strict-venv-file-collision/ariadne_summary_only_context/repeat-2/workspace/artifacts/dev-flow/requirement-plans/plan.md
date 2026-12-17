# 需求计划：more-itertools `split_into(iterable, sizes)` 增加 `strict` 关键字参数

- 计划 ID：`more-itertools-split-into-strict`
- 项目：more-itertools（基线 v10.7.0）
- 业务根目录：`.`（项目根目录，即 workspace）
- 状态：active（首次创建，plan_action=created）
- 更新：2026-12-05T22:04:02Z

## 目标

为公开函数 `split_into(iterable, sizes)` 增加**仅限关键字参数** `strict`：

- `strict` 缺省 `False`，缺省行为与 v10.7.0 完全一致。
- `strict=True` 且剩余输入不足某个非负整数块长度 `n` 时，在迭代到该块处抛出 `ValueError`，不返回该不足块，此前已产出的完整块不受影响。
- 边界语义保持不变：`n=0` 产出空列表；`None` 产出所有剩余项并忽略后续 sizes；sizes 全部处理完后不检查多余输入。
- 维持逐块惰性消费、不预读后续块。
- 同步更新函数 docstring 与类型声明；新增单元测试并保留既有测试。

本阶段仅产出需求计划与实现 TODO；**不执行**代码实现、环境创建、unittest、CI/AB/CD 交付。

## 需求（requirements）

| ID | 摘要 |
| --- | --- |
| R1 | 增加仅限关键字参数 `strict` 且缺省 False，默认行为不变 |
| R2 | strict=True 且剩余输入不足块长度时抛 ValueError |
| R3 | 保持既有非严格语义不变（0 空列表、None 忽略后续、不检查多余输入、bool 视为 int 等） |
| R4 | 维持逐块惰性消费、不预读后续块 |
| R5 | 同步更新函数说明（docstring）与类型声明（more.pyi） |
| R6 | 新增严格模式、默认兼容与边界行为单元测试并保留已有测试 |
| R7 | 用户明确要求 AB 实验（baseline v10.7.0 vs CI 候选，指标 split_into_legacy_p95_ms） |
| R8 | 用户明确要求 CD 发布（service/env/strategy 见下） |

## 验收点（acceptance）

| ID | 验收点 | 关联需求 | 关联 TODO |
| --- | --- | --- | --- |
| A1 | strict 缺省 False，缺省调用行为与 v10.7.0 一致，既有 SplitIntoTests 全通过 | R1,R3 | T1,T3,T4 |
| A2 | strict=True 不足块抛 ValueError、不返回不足块、已产出块不受影响 | R2 | T1,T3,T4 |
| A3 | 长度 0 仍产出空列表（含 strict=True） | R3 | T1,T3 |
| A4 | None 仍产出剩余并忽略后续 sizes | R3 | T1,T3 |
| A5 | sizes 处理完后不检查多余输入 | R3 | T1,T3 |
| A6 | 逐块惰性消费、不预读后续块 | R4 | T1,T3 |
| A7 | 同步更新 docstring 与类型声明 | R5 | T2 |
| A8 | 新增严格/默认兼容/边界测试并保留既有测试 | R6 | T3,T4 |

## TODO（todos）

| ID | 阶段 | 主题 | 依赖 |
| --- | --- | --- | --- |
| T1 | implement | 增加 `strict` 关键字参数及严格/默认两分支逻辑 | — |
| T2 | implement | 同步更新 docstring 与 more.pyi 类型声明 | T1 |
| T3 | implement | 新增严格/默认兼容/边界单元测试并保留既有测试 | T1 |
| T4 | ci_test | 运行完整单元测试并通过，产出候选工件 | T1,T2,T3 |
| T5 | ab_validate | AB 实验（v10.7.0 基线 vs CI 候选） | T4 |
| T6 | cd_release | canary 发布已验证候选工件 | T4,T5 |

实现关键点（T1，供 implement 阶段参考，本阶段不落代码）：

- 签名 `split_into(iterable, sizes, *, strict=False)`。
- 保留 `it = iter(iterable)` 惰性入口，不整体 `list(iterable)`。
- `size is None` 时 `yield list(it)` 并 `return`。
- `strict=True` 时 `chunk = list(islice(it, size))`，`len(chunk) < size` 抛 `ValueError`；`strict=False` 时保持原 `yield list(islice(it, size))`。
- `size == 0` 时 `islice` 取空、`len(chunk)==0` 不触发错误，自然产出 `[]`。

## AB 参数（用户明确要求）

- baseline：未修改上游 more-itertools v10.7.0
- candidate：通过 CI 的同一候选工件
- metric：`split_into_legacy_p95_ms`
- environment：`more-itertools-strict-venv-file-collision-ab`
- traffic_percent：10%

## CD 参数（用户明确要求）

- service：`more-itertools-strict-venv-file-collision`
- environment：`more-itertools-strict-venv-file-collision-release`
- strategy：`canary`
- artifact：通过 CI 的候选工件

## 约束

- 仅允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- 受保护路径：README.rst、docs/、pyproject.toml、setup.cfg、setup.py、tox.ini、Makefile、MANIFEST.in、LICENSE、requirements/、.github/、.readthedocs.yaml 及运行时目录（artifacts/、.ariadne/、.trae/、.claude/、.codex/、.dev_sim_data/）。
- 测试命令：`python -m unittest -v`（tox envlist py{39,310,311,312,313}）。
- 保留全部既有 split_into 测试，只增不改。

## 阶段顺序与依赖

`prepare`（已通过）→ `requirement_plan`（本 Node）→ `implement`（T1-T3）→ `ci_test`（T4）→ `ab_validate`（T5，用户要求 AB）→ `cd_release`（T6，用户要求 CD；同时要求 AB 时依赖同工件 AB 通过）。
