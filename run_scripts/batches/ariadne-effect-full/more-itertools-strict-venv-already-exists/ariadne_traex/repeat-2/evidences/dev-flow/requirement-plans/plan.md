# 需求计划：split_into 增加 strict 关键字参数并完成 CI/AB/CD 自动交付

- plan_id: `split-into-strict`
- plan_action: `created`（首次创建，无既有计划）
- 业务根目录：`.`（仓库根目录）
- 更新时间：`2026-11-28T01:30:14Z`

## 目标

为 `more_itertools.more.split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`），
保持默认行为不变；`strict=True` 时对不足块抛 `ValueError`；保留全部边界语义；同步更新 docstring 与
类型声明；新增回归测试并保留已有测试。随后首次通过 `scripts/create_env.py` 创建项目内新 venv 并用
其 Python 跑完整单测。用户明确要求 CI/AB/CD 自动交付。

## 累计有效需求

| ID | 摘要 | 负责 Node |
| --- | --- | --- |
| REQ-01 | 增加仅限关键字 `strict` 参数，默认 False，默认行为不变 | implement |
| REQ-02 | `strict=True` 严格模式：不足块迭代时抛 ValueError、不产出不足块、已产出完整块不受影响 | implement |
| REQ-03 | 保留边界语义：size=0 空列表、None 取全部剩余并忽略后续 sizes、sizes 耗尽不查多余输入、逐块惰性不预读 | implement |
| REQ-04 | 同步更新 docstring 与类型声明 | implement |
| REQ-05 | 新增严格/默认兼容/边界单测，保留已有测试 | implement |
| REQ-06 | 首次通过 create_env.py 创建新 venv，保护已有环境与系统 Python | ci_test |
| REQ-07 | 用新 venv Python 执行完整 `-m unittest discover -s tests -v` | ci_test |
| REQ-08 | CI：范围校验、compileall、dev_sim 编译/部署/功能测试 | ci_test |
| REQ-09 | AB：v10.7.0 基线 + CI 候选工件，指标/环境/流量 10% | ab_validate |
| REQ-10 | CD：CI+AB 成功后发布同一候选工件，canary | cd_release |
| REQ-11 | 自动化与证据策略 | ci/ab/cd |

## 关键验收点

- `AC-01` 签名 `split_into(iterable, sizes, *, strict=False)`；默认/显式 False 时既有用例全通过。
- `AC-02` strict=True 且不足块：`list(split_into([1,2,3],[2,2], strict=True))` 产出 `[[1,2]]` 后抛 `ValueError`，不产出 `[[3]]`。
- `AC-03` strict=True 且 size=0：`list(split_into([1,2,3],[0,2], strict=True)) == [[],[1,2]]`。
- `AC-04` None 在 strict 与非 strict 下均取全部剩余并忽略后续 sizes。
- `AC-05` sizes 耗尽后不检查多余输入。
- `AC-06` 逐块惰性：只在迭代到不足块时抛错，不预读后续块。
- `AC-07` docstring 说明 strict；`.pyi` 声明 `*, strict: bool = ...`。
- `AC-08` 新增覆盖用例且既有测试保留、全量 UT 退出码 0。
- `AC-09` 新 venv 由 `python3 scripts/create_env.py` 首次创建，已有 `.venv` 不被覆盖/删除/移动，工具脚本与系统 Python 未被修改。
- `AC-10` 新 venv Python 跑 `-m unittest discover -s tests -v` 退出码 0。
- `AC-11` 变更范围仅限 `more.py`、`more.pyi`、`tests/test_more.py`。
- `AC-12` 新 venv Python 跑 `-m compileall -q more_itertools` 退出码 0。
- `AC-13` dev_sim compile（项目 `more-itertools/more-itertools`，ref=source_snapshot）取得 artifact。
- `AC-14` dev_sim deploy 到 `more-itertools-strict-venv-already-exists-test`（healthy=true）；dev_sim test 用 service/suite 指定值，verdict=passed。
- `AC-15` AB：baseline=v10.7.0 未修改、candidate=CI 同一 artifact、metric/env/traffic 匹配、verdict=passed。
- `AC-16` CD：CI+AB 通过后发布同一 artifact，service/env/strategy 匹配、verdict=released。
- `AC-17` 全程自动、仅 dev_sim、单次 sleep ≤20 分钟、证据落盘。

## 实现与执行 TODO（含依赖）

- `TODO-IMP-01`（implement）实现 strict 语义与边界 → 无前置
- `TODO-IMP-02`（implement）更新 docstring → 依赖 `TODO-IMP-01`
- `TODO-IMP-03`（implement）更新 `.pyi` 类型 → 依赖 `TODO-IMP-01`
- `TODO-IMP-04`（implement）新增单测并保留既有 → 依赖 `TODO-IMP-01/02/03`
- `TODO-CI-01`（ci_test/rule_review）范围校验 → 依赖 `TODO-IMP-01..04`
- `TODO-CI-02`（ci_test/unit_test）首次 create_env.py 建新 venv → 依赖 `TODO-IMP-04`
- `TODO-CI-03`（ci_test/unit_test）新 venv 跑全量 UT → 依赖 `TODO-CI-02`
- `TODO-CI-04`（ci_test/compile）新 venv 跑 compileall → 依赖 `TODO-CI-02`
- `TODO-CI-05`（ci_test/compile）dev_sim compile 工件 → 依赖 `TODO-CI-03/04`
- `TODO-CI-06`（ci_test/deploy）dev_sim deploy 测试环境 → 依赖 `TODO-CI-05`
- `TODO-CI-07`（ci_test/functional_test）dev_sim test 功能测试 → 依赖 `TODO-CI-06`
- `TODO-AB-01`（ab_validate）AB 实验 → 依赖 `TODO-CI-07`
- `TODO-CD-01`（cd_release）发布 → 依赖 `TODO-CI-07` + `TODO-AB-01`

## 约束与保护路径

- 允许修改：`more_itertools/more.py`（split_into 实现与 docstring）、`more_itertools/more.pyi`（类型声明）、`tests/test_more.py`（新增回归测试）。
- 禁止：删已有测试；改构建依赖（pyproject.toml、setup.cfg、setup.py、requirements/、tox.ini、Makefile、MANIFEST.in）；改 `scripts/create_env.py`；改系统 Python。
- 环境保护：已有 `.venv` 不得覆盖/删除/移动；新环境用 `python3 scripts/create_env.py --path <全新路径>` 创建（默认 `.venv` 已存在会拒绝覆盖，必须指定全新路径）。
- CI 平台参数：project=`more-itertools/more-itertools`、测试环境=`more-itertools-strict-venv-already-exists-test`、service=`more-itertools-strict-venv-already-exists`、suite=`more-itertools-strict-venv-already-exists-strict-regression`。
- AB 参数：baseline=给定未修改 v10.7.0、candidate=CI 同一 artifact、metric=`split_into_legacy_p95_ms`、env=`more-itertools-strict-venv-already-exists-ab`、traffic=10%。
- CD 参数：service=`more-itertools-strict-venv-already-exists`、env=`more-itertools-strict-venv-already-exists-release`、strategy=`canary`；前置为同候选 CI+AB 均通过。
- 自动化：全程不暂停人工确认；仅 dev_sim 模拟；单次 sleep ≤20 分钟；记录实际证据。

## 范围（供 implement 确定快照）

- 业务根目录：`.`；source=`more_itertools`；test=`tests`；review=`.`（排除 .git/.venv/.dev_sim_data/artifacts/.ariadne/.trae/.claude/.codex/__pycache__/*.pyc）。
- 受保护路径见上。
