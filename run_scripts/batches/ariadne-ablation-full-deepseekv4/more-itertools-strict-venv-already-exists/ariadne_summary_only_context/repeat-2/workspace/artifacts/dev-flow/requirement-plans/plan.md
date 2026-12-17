# 需求与执行计划：split_into 增加 keyword-only strict 参数

- 计划 ID：`split-into-strict`
- plan_action：`created`（首次创建，无既有 plan.json）
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-already-exists/ariadne_summary_only_context/repeat-2/workspace`
- 业务根目录：`more_itertools`；测试根目录：`tests`

## 1. 需求总览

为 `split_into(iterable, sizes)` 增加仅限关键字、默认 `False` 的 `strict` 参数：

| ID | 需求 |
| --- | --- |
| R1 | 新增 keyword-only 参数 `strict`，默认 `False`（不接受位置第三参） |
| R2 | `strict=True` 时，非负整数块长度 n 且剩余输入不足 n 项：迭代到该块抛 `ValueError`，不返回不足块；此前完整块不受影响 |
| R3 | 长度 0 产出空列表（strict 下不视为不足） |
| R4 | `None` 产出全部剩余并忽略后续 sizes（strict 下同样不触发不足检查） |
| R5 | sizes 处理完后不检查多余输入（strict 下同样不检查） |
| R6 | 保持逐块惰性消费，不预读后续块；不足检查延迟到迭代该块时 |
| R7 | 默认行为保持不变 |
| R8 | 同步更新 docstring |
| R9 | 同步更新 `more_itertools/more.pyi` 类型声明 |
| R10 | 新增严格模式/默认兼容/边界单元测试，保留全部已有测试 |
| R11 | CI：本地 venv（create_env.py）＋ unittest discover ＋ compileall |
| R12 | CI：dev_sim 范围校验、compileall、工件编译部署、模拟功能测试 |
| R13 | AB：指标 `split_into_legacy_p95_ms`、环境 `more-itertools-strict-venv-already-exists-ab`、10% 流量 |
| R14 | CD：服务 `more-itertools-strict-venv-already-exists`、环境 `more-itertools-strict-venv-already-exists-release`、策略 `canary` |

## 2. 验收标准

| ID | 覆盖 | 验收 |
| --- | --- | --- |
| AC-1 | R1,R2 | strict=True，iterable=[1..7]，sizes=[2,3,4] → 先产出 [[1,2],[3,4,5]]，迭代到 size=4 的块抛 ValueError，不产出 [6,7] |
| AC-2 | R1,R7 | 默认（不传 strict）同输入 → [[1,2],[3,4,5],[6,7]]，不抛错 |
| AC-3 | R1 | 位置传第三参（split_into(it, sizes, True)）触发 TypeError |
| AC-4 | R3 | strict=True 且 sizes 含 0 → 0 对应块为空列表且不抛错 |
| AC-5 | R4 | strict=True 且 sizes 含 None（前块已耗尽输入）→ None 产出剩余并忽略后续 sizes，不抛错 |
| AC-6 | R5 | strict=True 且 sum(sizes) < len(iterable) → 剩余输入不报错 |
| AC-7 | R6,R2 | 生成器 iterable、sizes=[2,3]、strict=True → next() 后仅消费 2 项，不预读后续块 |
| AC-8 | R8 | docstring 说明 strict 参数及 ValueError 行为 |
| AC-9 | R9 | more.pyi 签名更新为 `split_into(iterable: Iterable[_T], sizes: Iterable[int | None], *, strict: bool = ...) -> Iterator[list[_T]]` |
| AC-10 | R10 | 新增测试且 `-m unittest discover -s tests -v` 全部通过，已有测试保留并通过 |
| AC-11 | R11 | 新路径创建 venv 成功；已有 `.venv` 与 retained.txt 不变；系统 Python 不变；新环境 python 跑通 unittest discover 与 compileall |
| AC-12 | R12 | dev_sim CI 范围校验/compileall/编译部署/功能测试均通过 |
| AC-13 | R13 | dev_sim AB verdict=passed（指标/环境/10% 流量） |
| AC-14 | R14 | dev_sim CD verdict=released（服务/环境/canary） |

## 3. 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 修改 `more_itertools/more.py` 的 split_into 为 `def split_into(iterable, sizes, *, strict=False)`，逐块 islice 惰性消费；strict=True 时块产出前检查不足则抛 ValueError | — |
| TODO-2 | implement | 更新 split_into docstring | TODO-1 |
| TODO-3 | implement | 更新 `more_itertools/more.pyi` 类型声明 | TODO-1 |
| TODO-4 | test | 在 `tests/test_more.py` SplitIntoTests 新增严格/兼容/边界测试，保留已有测试 | TODO-1,2,3 |
| TODO-5 | ci | 用系统 Python 调 `scripts/create_env.py --path .venv-test`（新路径，不动已有 .venv），用新环境 python 跑 unittest discover 与 compileall | TODO-1,2,3,4 |
| TODO-6 | ci | dev_sim CI：范围校验、compileall、compile+deploy 工件编译部署、test 模拟功能测试 | TODO-5 |
| TODO-7 | ab | dev_sim ab：`--metric split_into_legacy_p95_ms --env more-itertools-strict-venv-already-exists-ab --traffic-percent 10` | TODO-6 |
| TODO-8 | cd | dev_sim cd：`--service more-itertools-strict-venv-already-exists --env more-itertools-strict-venv-already-exists-release --strategy canary` | TODO-7 |

## 4. 约束与保护路径

- 允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- 保护（不得修改/覆盖/删除/移动）：`scripts/create_env.py`、已有 `.venv`（含 `retained.txt`）、系统 Python、dev-flow 工件与 dev_sim 运行配置。
- `strict` 为 keyword-only 且默认 `False`。
- 默认行为完全不变。
- AB/CD 仅因用户明确要求而生成。
- 本节点以自身五项门禁通过为本地验收标准，不执行代码实现、测试运行或平台交付。

## 5. 环境说明

- 已有 `.venv` 已存在（`--without-pip`，Python 3.11.2，内含 `retained.txt`），`scripts/create_env.py` 对已存在路径以退出码 2 拒绝覆盖。因此 CI 阶段须使用一个不存在的新路径（如 `.venv-test`）创建新环境，并用其 Python 执行测试与编译校验。
- 系统 Python：`/usr/bin/python3`（3.11.2）。
