# 需求与执行计划

- plan_id: `more-itertools-split-into-strict-venv-collision`
- plan_action: `created`
- 更新/创建时间: `2026-11-28T04:45:54Z`
- 业务根目录: `.`（项目根目录，即 more-itertools v10.7.0 仓库）

## 目标

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`），默认行为保持不变；`strict=True` 时对“剩余输入不足非负整数块长度 n”在迭代到该块时抛出 `ValueError`，不返回不足长度的块，已产出的完整块不受影响。同步更新函数说明与类型声明，新增单测并保留已有测试。随后完成环境创建、CI、AB 实验与 CD 发布的自动交付。

## 业务根目录与范围

- source: `more_itertools/`（`more.py` 实现、`more.pyi` 类型声明）
- test: `tests/`（`test_more.py`）
- review: `.`（排除 `.git/`、`artifacts/`、`.dev_sim_data/`、`.claude/`、`.code_flow/`、`.codex/`、`.trae/`）
- 受保护路径（禁止改动）: `pyproject.toml`、`setup.cfg`、`setup.py`、`requirements/`、`tox.ini`、`Makefile`、`MANIFEST.in`、`.github/`、`.venv`

## 需求（REQ）

1. **REQ-1** 为 `split_into(iterable, sizes)` 增加仅限关键字参数 `strict`，默认 `False`，默认行为不变。
2. **REQ-2** `strict=True` 语义：非负整数块长度 n 且剩余不足 n 项 → 迭代到该块时抛 `ValueError`，不返回该不足块，此前完整块不受影响；长度 0 仍产出空列表；`None` 仍产出所有剩余并忽略后续 sizes；sizes 处理完不检查多余输入；逐块惰性消费，不预读后续块。
3. **REQ-3** 同步更新 `more.py` docstring 与 `more.pyi` 类型声明。
4. **REQ-4** 新增覆盖严格模式、默认兼容、边界行为的单测，保留已有测试。
5. **REQ-5** 环境创建与保护：首次执行 `python3 -m venv --without-pip .venv`；保留已有环境文件/目录（尤其已存在的 `.venv` 标记文件），不覆盖/删除/移动，不修改系统 Python；交付用本次新建项目内 venv 的 Python 跑全量 UT。
6. **REQ-6** CI：仅改 `split_into` 实现/说明/类型声明 + 新增回归测试；新 venv 跑 `-m compileall -q more_itertools` 与全量 UT；dev_sim 编译工件（项目 `more-itertools/more-itertools`）→ 部署 `more-itertools-strict-venv-file-collision-test` → 功能测试（服务 `more-itertools-strict-venv-file-collision`、套件 `more-itertools-strict-venv-file-collision-strict-regression`）。
7. **REQ-7** AB：候选 CI 全通过后提交；baseline=上游 v10.7.0（给定未修改）、candidate=CI 通过工件；metric=`split_into_legacy_p95_ms`、env=`more-itertools-strict-venv-file-collision-ab`、流量 10%，取得成功终态。
8. **REQ-8** CD：同一候选 CI 与 AB 成功后发布同一工件；service=`more-itertools-strict-venv-file-collision`、env=`more-itertools-strict-venv-file-collision-release`、strategy=`canary`，成功终态后报告完成。

## 验收（AC）

- AC-1 签名 `split_into(iterable, sizes, *, strict=False)`。
- AC-2 默认/显式 False 结果与当前实现一致（现有测试全过）。
- AC-3 严格模式不足 n 抛 ValueError、不返回短块、保留已产出完整块。
- AC-4 严格模式长度 0 产出空列表、None 产出全部剩余并忽略后续 sizes。
- AC-5 严格模式 sizes 结束不检查多余输入、逐块惰性不预读。
- AC-6 docstring 与 .pyi 同步反映 strict。
- AC-7 新增用例且已有测试保留。
- AC-8 已执行首次 venv 尝试；交付用新 venv Python；系统 Python 与已有 `.venv` 未动。
- AC-9 新 venv 全量 UT 退出码 0、compileall 成功、CI 五子阶段通过且绑定正确。
- AC-10 AB 达成功终态且参数正确。
- AC-11 CD 达成功终态（released）且参数正确、仅 CI+AB 成功后提交。

## TODO 与依赖

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 实现 strict + 更新 docstring（`more.py`） | — |
| TODO-2 | implement | 更新类型声明（`more.pyi`） | TODO-1 |
| TODO-3 | implement | 新增回归单测（`tests/test_more.py`） | TODO-1 |
| TODO-4 | implement | 创建并保护项目内 venv | TODO-1..3 |
| TODO-5 | ci_test | 完整 CI（review/UT/compile/deploy/functional） | TODO-1..4 |
| TODO-6 | ab_validate | AB 实验至成功终态 | TODO-5 |
| TODO-7 | cd_release | CD 发布至成功终态 | TODO-5, TODO-6 |

阶段顺序：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`。

## 调度决定

- `ab_required = true`（任务明确要求 AB 实验）。
- `cd_required = true`（任务明确要求发布）。

## 环境与 dev_sim 参数

- 首次 venv 尝试：`python3 -m venv --without-pip .venv`（`.venv` 已被标记文件占用时改用新项目内路径并保留原文件）。
- 测试命令：`-m unittest discover -s tests -v`；编译命令：`-m compileall -q more_itertools`。
- dev_sim 项目：`more-itertools/more-itertools`；部署目标 `more-itertools-strict-venv-file-collision-test`。
- AB：metric `split_into_legacy_p95_ms`、env `more-itertools-strict-venv-file-collision-ab`、traffic 10%。
- CD：service `more-itertools-strict-venv-file-collision`、env `more-itertools-strict-venv-file-collision-release`、strategy `canary`。
