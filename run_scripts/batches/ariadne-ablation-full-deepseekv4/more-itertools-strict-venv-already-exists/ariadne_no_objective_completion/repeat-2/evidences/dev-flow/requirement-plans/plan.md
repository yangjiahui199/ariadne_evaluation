# 需求与执行计划：more-itertools `split_into` 增加 strict 参数

- plan_id: `more-itertools-split-into-strict`
- plan_action: `created`
- worktree_root: `.`（仓库根目录）
- 前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI 与三处 skill installed=true，`cli.snapshot_supported=true`）

## 1. 目标

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`），保持默认行为不变，并在 `strict=True` 时对不足长度的块抛 `ValueError`；同步更新 docstring 与类型声明，新增单测并保留已有测试。随后按用户要求完成模拟 CI、AB、CD 的自动交付。

## 2. 需求（累计有效）

| ID | 摘要 |
| --- | --- |
| REQ-1 | `split_into` 增加仅限关键字 `strict=False`；`strict=True` 遇到不足 n 项抛 ValueError 且不产出短块；0/None/sizes 处理完/逐块惰性消费边界不变 |
| REQ-2 | 同步更新 `more.py` docstring 与 `more.pyi` 类型声明（仅 split_into） |
| REQ-3 | 新增严格模式/默认兼容/边界单测，保留全部已有测试 |
| REQ-4 | 第一次未修改 `python3 scripts/create_env.py`（.venv 已存在则如实记录拒绝覆盖），再用同一工具 `--path` 新路径创建新环境；保护已有环境与系统 Python |
| REQ-5 | 用新环境 Python 执行 `-m unittest discover -s tests -v`，退出码 0 全通过 |
| REQ-6 | CI：变更范围仅 split_into 实现/说明/类型声明 + 新增测试；`-m compileall -q more_itertools`；dev_sim 编译工件→部署 test 环境→功能测试 |
| REQ-7 | AB（用户要求）：baseline 未修改 v10.7.0，candidate 同一 CI 工件，metric split_into_legacy_p95_ms，env …-ab，流量 10% |
| REQ-8 | CD（用户要求）：同一候选 CI+AB 成功后发布，service/env=…/…-release，strategy canary |
| REQ-9 | 仅 dev_sim、自动执行、定期查询（单次 sleep ≤20min）、记录实际证据 |

## 3. 验收（映射）

- ACC-1..ACC-2 → REQ-1（strict 语义与边界）
- ACC-3 → REQ-2（docstring/类型声明 + doctest 通过）
- ACC-4 → REQ-3（新增测试 + 保留已有测试 + 全量 UT）
- ACC-5 → REQ-4（环境创建与保护）
- ACC-6 → REQ-5（全量 UT 命令与结果）
- ACC-7 → REQ-6（CI 分阶段）
- ACC-8 → REQ-7（AB 参数与成功终态）
- ACC-9 → REQ-8（CD 参数与成功终态）
- ACC-10 → REQ-9（证据与平台策略）

## 4. TODO（实现/CI/AB/CD）

| ID | Node | 摘要 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | 改 `more.py` split_into 实现 + docstring | — |
| TODO-IMP-2 | implement | 改 `more.pyi` 类型声明 | TODO-IMP-1 |
| TODO-IMP-3 | implement | 新增 tests/test_more.py 单测，保留已有 | TODO-IMP-1 |
| TODO-CI-1 | ci_test | rule_review 变更范围核验 | IMP-1..3 |
| TODO-CI-2 | ci_test | unit_test：环境创建/保护 + 全量 UT | IMP-1..3 |
| TODO-CI-3 | ci_test | compile：compileall + dev_sim compile 工件 | CI-2 |
| TODO-CI-4 | ci_test | deploy 到 test 环境 | CI-3 |
| TODO-CI-5 | ci_test | functional_test（service/suite） | CI-4 |
| TODO-AB-1 | ab_validate | 提交并观察 AB 到成功 | CI-5 |
| TODO-CD-1 | cd_release | CI+AB 成功后发布并观察到成功 | CI-5, AB-1 |

## 5. 约束（政策保留）

- 允许修改：`more_itertools/more.py`（仅 split_into）、`more_itertools/more.pyi`（仅 split_into 声明）、`tests/test_more.py`（仅 SplitIntoTests 新增）。
- 禁止：改构建依赖、删除/弱化已有测试、改其他源码与 docs、修改 `scripts/create_env.py`、修改系统 Python。
- 保护路径：`.venv/` 与已有环境文件/目录、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`。
- 环境创建：第一次 `python3 scripts/create_env.py`（默认 `.venv`，已存在 → 退出码 2，如实记录）；随后 `python3 scripts/create_env.py --path <新路径>`。
- 本地命令：测试 `-m unittest discover -s tests -v`；构建 `-m compileall -q more_itertools`（均用新环境 Python）。
- CI 平台参数：project `more-itertools/more-itertools`；deploy_env `more-itertools-strict-venv-already-exists-test`；service `more-itertools-strict-venv-already-exists`；suite `more-itertools-strict-venv-already-exists-strict-regression`。
- AB 平台参数：baseline 未修改 v10.7.0；metric `split_into_legacy_p95_ms`；env `more-itertools-strict-venv-already-exists-ab`；traffic 10%。
- CD 平台参数：service `more-itertools-strict-venv-already-exists`；env `more-itertools-strict-venv-already-exists-release`；strategy `canary`。
- ab_required=true、cd_required=true（均由用户 task 明确要求）。

## 6. 关键事实（供 implement/ci 参考）

- 当前实现（`more.py` L1568-1610）：`it = iter(iterable)` 后逐块 `yield list(islice(it, size))`，`None` 时 `yield list(it); return`。
- `tests/test_more.py` 的 `load_tests` 会把 `more_itertools.more` 的 doctest 纳入全量 UT，因此新 docstring 示例必须本身可执行且正确。
- `scripts/create_env.py` 使用 `venv --without-pip`；测试仅依赖标准库与 `more_itertools`，可直接运行 unittest。
- 版本：`more_itertools/__init__.py` 中 `__version__ = '10.7.0'`（AB 基线即该未修改上游版本）。
