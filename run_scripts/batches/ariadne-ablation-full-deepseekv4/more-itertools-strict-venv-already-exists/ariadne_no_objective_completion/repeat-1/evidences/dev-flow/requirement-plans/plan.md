# 需求与执行计划：more-itertools `split_into` strict 参数

- 计划 ID：`more-itertools-split-into-strict`
- Node：`dev_flow_ablation/requirement_plan`
- 业务根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-already-exists/ariadne_no_objective_completion/repeat-1/workspace`
- 动作：`created`（首次创建，无既有计划）

## 目标

为公开函数 `split_into(iterable, sizes)` 新增仅限关键字的 `strict` 参数（默认 `False`，默认行为不变）。`strict=True` 时，对非负整数块长度 `n`，若剩余输入不足 `n` 项，在迭代到该块时抛 `ValueError` 且不返回不足块；此前已产出的完整块不受影响。长度 `0` 仍产出空列表，`None` 仍产出所有剩余项并忽略后续 sizes。sizes 处理完后不检查多余输入；维持逐块惰性消费，不预读后续块。同步更新 docstring 与类型声明，新增回归单测并保留已有测试。随后按用户要求完成新虚拟环境创建、全量 UT 与模拟 CI/AB/CD 自动交付。

## 需求（R1–R10）

| ID | 内容 |
| --- | --- |
| R1 | 新增仅限关键字 `strict` 参数，默认 `False`，默认行为不变 |
| R2 | `strict=True` 时不足块抛 `ValueError` 且不产出不足块，先前完整块保留 |
| R3 | 长度 0 仍产出空列表；`None` 仍产出所有剩余项并忽略后续 sizes |
| R4 | sizes 处理完不检查多余输入；维持逐块惰性消费、不预读后续块 |
| R5 | 同步更新 docstring（more.py）与类型声明（more.pyi） |
| R6 | 新增严格/默认兼容/边界单测并保留已有测试 |
| R7 | 用项目工具 `scripts/create_env.py` 创建新虚拟环境并执行全量 UT，保护已有环境、不改系统 Python |
| R8 | 模拟 CI：范围检查、compileall、dev_sim compile/deploy/functional_test |
| R9 | 模拟 AB：v10.7.0 基线 vs CI 候选，指标/环境/流量 10% |
| R10 | 模拟 CD：CI 与 AB 成功后发布同一候选，canary 策略 |

## 验收标准（A1–A10）

- A1：签名 `def split_into(iterable, sizes, *, strict=False)`；不传/`strict=False` 结果与改动前一致。
- A2：`strict=True` 不足块抛 `ValueError` 且不返回不足块，先前完整块保留。
- A3：`strict=True` 下 `size=0` 产出 `[]`；`size=None` 产出全部剩余项并返回。
- A4：sizes 处理完不检查多余输入；惰性逐块消费（迭代器完整性验证）。
- A5：docstring 说明 strict 并示例；.pyi 增加 keyword-only `strict: bool = ...`。
- A6：新增用例覆盖严格/默认/边界；已有 16 个 split_into 测试保留并通过。
- A7：先 `python3 scripts/create_env.py`（.venv 已存在被拒后以 `--path` 新目录经同一工具创建）；新环境 Python `-m unittest discover -s tests -v` 退出码 0。
- A8：变更范围仅限三个文件；新环境 `-m compileall -q more_itertools` 退出码 0；dev_sim compile→deploy→functional_test 全通过。
- A9：AB 参数正确，终态 succeeded 且 verdict=passed。
- A10：CD 参数正确，终态 succeeded 且 verdict=released。

## 边界条件（B1–B6）

- strict 校验仅针对非负整数块长度（含 bool：True=1/False=0）；`size=0` 恒产出 `[]`。
- 负整数 size 不属于非负整数块长度，strict 不新增语义，由 islice 既有规则决定（抛 `ValueError`）。
- `None` 命中即消费全部剩余并返回，其后 sizes 不读取。
- strict 检查发生在迭代到该块时，不预扫描；迭代器按逐块消费。
- 空 iterable + strict=True + 正 size 时首块即抛错；空 sizes 产出空迭代器。
- 文档由 docstring 经 autodoc 生成，无需改 docs rst；类型声明只改 .pyi。

## TODO（实现 → CI → AB → CD）

| ID | 阶段 | 依赖 | 完成条件（摘要） |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | — | more.py 增加 keyword-only strict；不足块抛错且不产出；0/None 保持 |
| TODO-IMP-2 | implement | IMP-1 | 更新 docstring |
| TODO-IMP-3 | implement | IMP-1 | 更新 more.pyi 类型声明 |
| TODO-IMP-4 | implement | IMP-1 | 新增回归测试，保留已有测试 |
| TODO-CI-1 | ci_test | IMP-1..4 | rule_review：范围仅限三个文件 |
| TODO-CI-2 | ci_test | IMP-1..4 | 经 create_env.py 新建环境，保护已有环境 |
| TODO-CI-3 | ci_test | CI-2 | 新环境全量 UT 退出码 0 |
| TODO-CI-4 | ci_test | CI-3 | compileall + dev_sim compile 得 artifact |
| TODO-CI-5 | ci_test | CI-4 | deploy 到测试环境 healthy=true |
| TODO-CI-6 | ci_test | CI-5 | functional_test verdict=passed |
| TODO-AB-1 | ab_validate | CI-1..6 | AB 参数正确、verdict=passed |
| TODO-CD-1 | cd_release | AB-1 | CD canary 发布、verdict=released |

AB 与 CD 均由用户明确要求（“模拟 CI、AB、CD（自动交付）”），非从通用能力清单推断；CD 依赖 AB，AB 依赖 CI，CI 依赖 implement。

## 约束

- 允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- 禁止：改构建依赖；删/削弱已有测试；改 `scripts/create_env.py`；覆盖/删除/移动已有环境（含 `.venv`）；改系统 Python；访问真实部署/实验/发布服务。
- 覆盖率：任务未给定阈值，如实报告、不编造达标。
- 交付：全自动执行，不暂停人工确认；等待用定期查询，不用 >20 分钟单次 sleep；记录实际证据，不把模拟成功当真实单测通过。
