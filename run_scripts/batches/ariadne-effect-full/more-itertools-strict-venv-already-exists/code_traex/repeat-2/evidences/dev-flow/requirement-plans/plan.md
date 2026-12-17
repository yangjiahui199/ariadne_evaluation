# requirement_plan：more-itertools `split_into` 增加仅限关键字 `strict` 参数

- 计划动作：`created`（首次创建，此前无 plan.json）
- 计划 ID：`requirement-plan-more-itertools-split-into-strict`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/code_traex/repeat-2/workspace`
- 业务根目录：`.`（仓库根）
- 版本基线：上游 more-itertools v10.7.0（`more_itertools/__init__.py` 中 `__version__ = '10.7.0'`）
- AB 要求：**是**（`ab_required=true`）
- CD 要求：**是**（`cd_required=true`）

## 需求概述

为公开函数 `more_itertools.more.split_into(iterable, sizes)` 增加仅限关键字参数 `strict`（默认 `False`），并同步更新说明、类型声明与回归测试；随后通过项目内工具新建虚拟环境跑全量 UT，并按要求执行模拟 CI、AB（10% 流量）与 CD（canary）。

## 功能需求（REQ）

| ID | 需求 |
| --- | --- |
| REQ-1 | `split_into(iterable, sizes, *, strict=False)`：`strict` 仅限关键字，默认 False |
| REQ-2 | 默认行为不变（与 v10.7.0 完全一致） |
| REQ-3 | `strict=True` 时非负整数块长度 n 若剩余输入 < n 项，迭代到该块时抛 `ValueError`，不返回不足块；此前已产出完整块不受影响 |
| REQ-4 | `strict=True` 边界：n=0 仍产空列表；None 仍产全部剩余并忽略后续 sizes；sizes 耗尽后不检查多余输入；逐块惰性，不预读后续块 |
| REQ-5 | 同步更新 docstring（`more.py`）与类型声明（`more.pyi`） |
| REQ-6 | 新增严格模式、默认兼容、边界单测；保留全部已有测试 |
| REQ-7 | 通过 `scripts/create_env.py` 新建项目内虚拟环境并跑全量 UT（保留已有环境，不改系统 Python） |
| REQ-8 | 模拟 CI：compileall + dev_sim compile/deploy/functional test，范围合法 |
| REQ-9 | AB：baseline=v10.7.0，candidate=CI artifact，metric=`split_into_legacy_p95_ms`，env=`more-itertools-strict-venv-already-exists-ab`，traffic=10% |
| REQ-10 | CD：service=`more-itertools-strict-venv-already-exists`，env=`more-itertools-strict-venv-already-exists-release`，strategy=`canary`，同一候选 artifact |

## 验收要点（ACC）

- ACC-1：`strict` 仅限关键字，位置传参抛 `TypeError`
- ACC-2：`strict=False` 全部既有 `SplitIntoTests` 通过
- ACC-3：`strict=True` 不足块抛 `ValueError`，且已 yield 的完整块仍可消费
- ACC-4：`strict=True` 的 0 块 / None 块 / 生成器完整性（惰性）边界
- ACC-5：docstring + `more.pyi` 均含 `strict`；`DocTestSuite('more_itertools.more')` 通过
- ACC-6：仅新增测试，无删除/弱化断言
- ACC-7：实际执行过首次 `python3 scripts/create_env.py`；用新环境 Python 跑 `-m unittest discover -s tests -v` 退出码 0；`.venv` 保留
- ACC-8：`-m compileall -q more_itertools` 退出码 0；dev_sim compile/deploy/functional 三项成功且参数匹配
- ACC-9：AB 终态 succeeded 且 verdict=passed，参数匹配
- ACC-10：CD 终态 succeeded 且 verdict=released，参数匹配

## TODO 与依赖

| ID | 类型 | 依赖 | 说明 |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | — | 修改 `split_into` 实现（strict 仅限关键字 + 严格模式） |
| TODO-IMP-2 | implement | IMP-1 | 更新 docstring |
| TODO-IMP-3 | implement | IMP-1 | 更新 `more.pyi` 类型签名 |
| TODO-IMP-4 | implement | IMP-1 | 新增测试 |
| TODO-CI-1 | ci | IMP-1..4 | 首次 env 创建尝试 + 新路径建环境 + 全量 UT |
| TODO-CI-2 | ci | CI-1 | compileall + dev_sim compile/deploy/functional |
| TODO-AB-1 | ab | CI-2 | AB 实验（用户明确要求） |
| TODO-CD-1 | cd | CI-2, AB-1 | CD 发布（用户明确要求） |

## 约束与保护

- 允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`
- 禁止：改构建依赖/打包配置；删/弱化已有测试；改 `scripts/create_env.py`；覆盖/删除/移动已有环境文件与目录；改系统 Python；改编排器/Node/平台配置；访问真实部署/实验/发布服务
- 环境：`.venv` 已存在（含 `retained.txt`，`--without-pip`，无 pip），必须保留；`python3 scripts/create_env.py` 默认路径 `.venv` 会因已存在被拒绝（预期），随后用新路径（如 `--path .venv-strict`）创建新环境
- 测试命令：`-m unittest discover -s tests -v`（用新环境 Python，从仓库根目录执行）
- 编译命令：`-m compileall -q more_itertools`（用新环境 Python）
- 覆盖率：task 未显式指定阈值，报告真实覆盖率，不降低/编造

## 变更范围与失效

- `plan_action=created`，`invalidated_nodes` 为空（无旧实现/CI/AB/CD 证据需要作废）
- AB/CD 由 task 明确要求，`ab_required=true`、`cd_required=true`，来源为本次用户任务
