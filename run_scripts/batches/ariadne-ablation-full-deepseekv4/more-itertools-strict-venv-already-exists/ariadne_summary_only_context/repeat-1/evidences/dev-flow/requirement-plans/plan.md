# 需求与执行计划：`split_into` 增加仅限关键字 `strict` 参数

- 计划产物：`artifacts/dev-flow/requirement-plans/plan.json`（主计划，同一份持续更新）
- 业务根目录：`.`（项目根目录）
- 创建时间：2026-12-05T15:49:36Z
- 上游基线：more-itertools v10.7.0（未修改）

## 需求摘要

为 `split_into(iterable, sizes)` 增加仅限关键字参数 `strict`（默认 `False`），默认行为与上游 v10.7.0 完全一致；`strict=True` 时对不足块在迭代到该块时抛 `ValueError` 且不返回该不足块。同步更新 docstring 与类型声明（`more.pyi`），新增单测并保留已有测试。交付流水线：不动已有环境、不修改系统 Python，用 `scripts/create_env.py` 创建新环境跑 UT，用 dev_sim 模拟 CI 五阶段；用户明确要求 AB 与 CD。

## 需求清单

| ID | 需求 |
| --- | --- |
| R1 | 仅限关键字 `strict` 参数，默认 `False`，默认行为与 v10.7.0 一致 |
| R2 | `strict=True` 不足块在迭代到该块时抛 `ValueError`，不返回该块，之前完整块不受影响 |
| R3 | 长度 0 仍产出空列表（含 strict=True） |
| R4 | `None` 仍产出全部剩余项并忽略后续 sizes（含 strict=True） |
| R5 | sizes 处理完后不检查多余输入 |
| R6 | 逐块惰性消费、不预读后续块 |
| R7 | 更新 docstring 与 `more.pyi` 类型声明 |
| R8 | 新增严格模式/默认兼容/边界单测，保留已有测试 |
| R9 | 环境与本地 UT 交付要求（不动已有环境/系统 Python，新环境跑 UT） |
| R10 | CI 五阶段交付要求（变更范围检查、UT、compileall、构建/部署/功能测试） |
| R11 | AB（用户明确要求）：基线 v10.7.0、指标 `split_into_legacy_p95_ms`、环境 `more-itertools-strict-venv-already-exists-ab`、流量 10% |
| R12 | CD（用户明确要求）：服务 `more-itertools-strict-venv-already-exists`、环境 `...-release`、策略 canary |

## 验收标准（映射到需求）

- A1→R1：`strict` 仅限关键字；省略/False 时输出与 v10.7.0 完全一致。
- A2→R2：`strict=True` 不足块抛 `ValueError`，不产出不足块，之前完整块可用且内容正确。
- A3→R3：`strict=True` 且块长 0 仍产出 `[]`。
- A4→R4：`strict=True` 且遇到 `None` 仍产出剩余全部并忽略后续 sizes。
- A5→R5：sizes 耗尽后多余输入不检查、不抛错。
- A6→R6：生成器输入只按需消费，不预读后续块；sizes 迭代器到 None 即止。
- A7→R7：docstring 含 strict 语义与 doctest（含抛错示例）；`more.pyi` 增加 `*, strict: bool = ...`。
- A8→R8：新增 strict/默认兼容/边界用例，保留全部既有 `SplitIntoTests` 用例。
- A9→R9：`.venv`（含 retained.txt）与系统 Python 不被改动；`python3 scripts/create_env.py`（`.venv` 已存在须用 `--path` 新目录）建新环境；新环境 Python 跑 `-m unittest discover -s tests -v` 退出码 0。
- A10→R10：CI 五阶段全 passed，artifact_alignment 通过。
- A11→R11：`dev_sim ab create` 参数正确，get `succeeded` 且 `verdict=passed`。
- A12→R12：`dev_sim cd create` 参数正确，get `succeeded` 且 `verdict=released`，发布前有同 artifact 的 AB 通过证据。

## 实现 TODO（含 CI/AB/CD）

| ID | 归属 Node | 依赖 | 完成条件（摘要） |
| --- | --- | --- | --- |
| T-impl-1 | implement | — | 修改 `split_into` 签名/实现 + docstring（`more.py`） |
| T-impl-2 | implement | T-impl-1 | 更新 `more.pyi` 类型声明 |
| T-impl-3 | implement | T-impl-1,T-impl-2 | 新增并保留单测（`tests/test_more.py`） |
| T-ci-1 | ci_test | T-impl-1..3 | 新环境 + UT + CI 五阶段全通过 |
| T-ab-1 | ab_validate | T-ci-1 | AB 验证 passed |
| T-cd-1 | cd_release | T-ci-1,T-ab-1 | CD 发布 released |

## 关键约束

- 允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- 受保护：`.venv`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`artifacts/dev-flow/prepare`。
- 政策：不改动/覆盖/删除/移动已有环境文件与目录；不修改系统 Python；保留已有测试。
- 交付：见 `plan.json` 的 `constraints.delivery`（环境创建、UT、本地编译、CI/AB/CD 参数、监控约定）。

## 流程顺序

`prepare` → `requirement_plan` → `implement` → `ci_test` → `ab_validate` → `cd_release`（AB/CD 由用户明确要求启用）。
