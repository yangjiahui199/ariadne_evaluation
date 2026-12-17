# 需求与执行计划：split_into 增加 keyword-only `strict` 参数

- plan_id: `split-into-strict-venv-already-exists`
- node_ref: `dev_flow_ablation/requirement_plan`
- plan_action: `created`（无已有需求计划产物，本次首次创建）

## 摘要

为 `more_itertools.split_into(iterable, sizes)` 新增仅限关键字的 `strict` 参数，默认 `False`，默认行为保持不变。`strict=True` 时对非负整数块长做严格校验：剩余不足 n 项时在迭代到该块时抛 `ValueError` 且不返回该不足块，已产出完整块不受影响；`0` 仍产出空列表、`None` 仍产出全部剩余并忽略后续 sizes、sizes 处理完不检查多余输入、维持逐块惰性消费不预读后续块。同步更新 docstring 与 `.pyi` 类型声明，新增严格模式/默认兼容/边界单测并保留已有测试。

随后从仓库根执行 `python3 scripts/create_env.py` 创建新环境（不改工具、保护已有环境、不改系统 Python），用新环境 Python 跑全量 `unittest` 与 `compileall`；再按用户明确要求依次执行 dev_sim 的 CI、AB、CD，并产出交付报告。

## 需求（requirements）

| ID | 需求 |
| --- | --- |
| REQ-SIG | 新增 keyword-only `strict=False`，只能关键字传入；默认行为与现状完全一致、向后兼容 |
| REQ-STRICT | `strict=True` 核心语义：非负整数 n 剩余不足时该块迭代抛 `ValueError` 且不返回短块；已产出完整块不受影响；`0` 产空列表；`None` 产全部剩余并忽略后续 sizes |
| REQ-EDGE | `strict=True` 边界：`0` 空列表；`None` 忽略后续 sizes；sizes 处理完不检查多余输入；逐块惰性、不预读后续块 |
| REQ-DOCS | 更新 docstring 与 `more.pyi` 类型声明（`strict: bool = ...`） |
| REQ-TESTS | 新增严格/默认兼容/边界单测，保留全部已有测试 |
| REQ-ENV | `python3 scripts/create_env.py` 首次创建尝试；新环境须由该工具创建（因 `.venv` 已存在，用 `--path` 新目录）；不改工具、保护已有环境、不改系统 Python |
| REQ-VERIFY | 用新环境 Python 执行 `-m unittest discover -s tests -v` 与 `-m compileall -q more_itertools` |
| REQ-CI | dev_sim：变更范围检查 → compileall → 编译工件 `more-itertools/more-itertools` → 部署 `...-test` → 服务/套件功能测试 success |
| REQ-AB | 仅用户明确要求：CI 通过后，baseline=v10.7.0、candidate=同一 CI 工件、指标 `split_into_legacy_p95_ms`、环境 `...-ab`、流量 10%，success 终态 |
| REQ-CD | 仅用户明确要求：CI+AB 通过后发布同一工件，服务 `more-itertools-strict-venv-already-exists`、环境 `...-release`、策略 `canary`，success 终态 |
| REQ-REPORT | 交付报告：改动、实际新环境路径、测试命令与结果、CI/AB/CD 真实终态证据 |
| REQ-SCOPE | 变更范围限制、自动执行、只用 dev_sim、单次 sleep ≤ 20 分钟且每 5 分钟轮询、记录实际证据 |

## 验收（acceptance，映射到需求）

- ACC-SIG → REQ-SIG：keyword-only `strict=False`；位置传入被拒；缺省时与既有行为逐项一致，既有 SplitIntoTests 全过。
- ACC-STRICT-1 → REQ-STRICT：严格模式短块抛 `ValueError` 且不返回短块，前序完整块已返回。
- ACC-STRICT-2 → REQ-STRICT：恰好足够时与默认模式一致。
- ACC-EDGE → REQ-EDGE：`0`/`None`/多余输入/惰性消费边界。
- ACC-DOCS → REQ-DOCS：docstring 与 `.pyi` 声明更新到位。
- ACC-TESTS → REQ-TESTS：新增用例覆盖三类场景，既有用例保留且通过。
- ACC-ENV → REQ-ENV：首次尝试实际执行 `create_env.py`；新环境由该工具 `--path` 新目录创建；已有 `.venv` 等未被动；系统 Python 未改。
- ACC-VERIFY → REQ-VERIFY：新环境 Python 全量 unittest 通过 + compileall 成功。
- ACC-CI → REQ-CI：CI 五阶段通过，范围合规，编译/部署/功能测试 success。
- ACC-AB → REQ-AB：AB success 终态（verdict=passed），参数正确。
- ACC-CD → REQ-CD：CD success 终态（verdict=released），参数正确。
- ACC-REPORT → REQ-REPORT：交付报告完整且含真实证据。
- ACC-SCOPE → REQ-SCOPE：未越界、自动、只用 dev_sim、轮询合规、证据落盘。

## TODO 与依赖

| TODO | 类型 | Node | 依赖 | 完成条件（要点） |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | implement | — | `more.py` split_into 增加 keyword-only `strict=False`，实现严格语义，更新 docstring |
| TODO-2 | implement | implement | TODO-1 | `more.pyi` 声明加 `strict: bool = ...` |
| TODO-3 | implement | implement | TODO-1 | 新增严格/默认/边界回归单测，保留既有测试 |
| TODO-4 | ci | ci_test | TODO-1..3 | 首次执行 `create_env.py`，`--path` 新目录建新环境，保护已有环境 |
| TODO-5 | ci | ci_test | TODO-4 | 新环境 Python 全量 unittest + compileall；范围检查 |
| TODO-6 | ci | ci_test | TODO-5 | dev_sim 编译工件→部署 `...-test`→功能测试 success |
| TODO-7 | ab | ab_validate | TODO-6 | AB（v10.7.0 基线 vs 同一 CI 工件）success |
| TODO-8 | cd | cd_release | TODO-6, TODO-7 | CD canary 发布同一工件 success |
| TODO-9 | report | delivery | TODO-8 | 交付报告（改动/新环境路径/命令/结果/证据） |

## 约束

- 变更范围：仅 `more_itertools/more.py`（split_into 实现与 docstring）、`more_itertools/more.pyi`（split_into 声明）、`tests/test_more.py`（SplitIntoTests 新增回归用例）。
- 禁止：改构建/打包依赖、删改既有测试断言、改 `scripts/create_env.py`、动已有环境文件/目录、改系统 Python。
- 自动执行，不暂停请求人工确认/清理；只用 dev_sim；单次 sleep ≤ 20 分钟、每 5 分钟轮询原任务 ID；记录实际证据，不把模拟成功当真实通过。

## 业务根目录与受保护路径

- 业务根目录：项目根目录（workspace）。
- 构建/测试路径：`more_itertools/`、`tests/`、`more_itertools/more.pyi`、`scripts/create_env.py`。
- 受保护路径：`.venv`、`scripts/create_env.py`、`pyproject.toml`、`setup.cfg`、`setup.py`、`requirements/`、`tox.ini`、`Makefile`、`MANIFEST.in`、`.github/`、`docs/`、`README.rst`、`.readthedocs.yaml`、`.gitignore`、`.gitattributes`。
- 前置：`artifacts/dev-flow/prepare/installation.json` 结论 succeeded，CLI 与三处 skill installed=true，`cli.snapshot_supported=true`（已确认）。

## 说明

- AB 与 CD 的 TODO 仅因用户明确要求而生成（来源：turns.jsonl 第 1 条用户 turn），不代表通用流程默认要求。
- 本计划由 requirement_plan 节点产出并通过五项门禁后落盘；不执行下游实现、测试或发布。
