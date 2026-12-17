# 需求与执行计划：split_into 增加 keyword-only strict 参数

- plan_id: `more-itertools-split-into-strict`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-file-collision/ariadne_no_objective_completion/repeat-1/workspace`
- 业务根目录：`.`
- 计划动作：首次创建（无既有 requirement-plans 产物）
- 前置：`artifacts/dev-flow/prepare/installation.json` 成功（CLI dev_sim 0.2.9，snapshot_supported=true，三处 skill installed=true）
- 用户需求来源：turns.jsonl 第 1 条（含“## 模拟 CI、AB、CD（自动交付）”段）

## 1. 有效需求（累计）

| ID | 阶段 | 摘要 |
| --- | --- | --- |
| REQ-1 | implement | `split_into(iterable, sizes)` 增加仅限关键字 `strict` 参数，默认 `False`，默认行为保持不变 |
| REQ-2 | implement | `strict=True` 严格语义边界（不足块抛 ValueError、0 空列表、None 取剩余、不检查多余输入、逐块惰性） |
| REQ-3 | implement | 同步更新 docstring 与 `more_itertools/more.pyi` 类型声明 |
| REQ-4 | implement | 新增覆盖严格模式/默认兼容/边界的单测，保留已有测试 |
| REQ-5 | ci_test | 首次环境创建 `python3 -m venv --without-pip .venv`；保留已有环境；真实功能回归 |
| REQ-6 | ci_test | CI：范围核查、全量 UT、compileall、编译工件、部署、功能测试 |
| REQ-7 | ab_validate | AB：基线 v10.7.0 vs 候选同工件，指标/环境/流量 10%（用户要求） |
| REQ-8 | cd_release | CD：同候选 CI+AB 成功后发布（用户要求） |
| REQ-9 | 跨阶段 | 自动交付与证据约束（无人暂停、仅 dev_sim、轮询≤20min、记录证据） |

### REQ-2 严格模式语义边界（关键）

strict=True 时：
- 非负整数块长度 n，剩余输入不足 n 项 → 迭代到该块抛 `ValueError`，**不返回**该不足块，此前已产出的完整块不受影响；
- 长度 0 仍产出空列表；
- None 仍产出全部剩余项并忽略后续 sizes；
- sizes 全部处理完后不检查多余输入；
- 维持逐块惰性消费，不预读后续块。

边界说明：负整数 n 不在 strict 语义范围（保持既有 `islice` 行为不变）；bool 按 0/1 整数处理（保持既有行为）。

## 2. 验收点

| ID | 需求 | 验收 |
| --- | --- | --- |
| ACC-1 | REQ-1 | strict 为 keyword-only 且默认 False；默认路径与改动前一致 |
| ACC-2a | REQ-2 | 剩余不足 n 时抛 ValueError 且不返回该块，此前完整块保留 |
| ACC-2b | REQ-2 | size=0 仍产出空列表 |
| ACC-2c | REQ-2 | None 取剩余并忽略后续 sizes |
| ACC-2d | REQ-2 | sizes 处理完不检查多余输入 |
| ACC-2e | REQ-2 | 逐块惰性消费，不预读后续块 |
| ACC-3 | REQ-3 | docstring 与 .pyi（`*, strict: bool = ...`）同步 |
| ACC-4 | REQ-4 | 新增单测且保留已有测试 |
| ACC-5 | REQ-5 | 首次 venv 命令、保留既有 .venv 文件、真实功能回归退出码 0 |
| ACC-6 | REQ-6 | CI 五阶段通过，compileall 退出码 0，工件/部署/功能测试参数正确 |
| ACC-7 | REQ-7 | AB 参数正确并取得成功终态（verdict=passed） |
| ACC-8 | REQ-8 | CD 参数正确并取得成功终态（verdict=released） |
| ACC-9 | REQ-9 | 自动交付与证据约束满足 |

## 3. TODO 与依赖

| ID | 阶段 | 依赖 | 完成条件（摘要） |
| --- | --- | --- | --- |
| TODO-IMP-1 | implement | - | split_into 实现 strict 语义 |
| TODO-IMP-2 | implement | IMP-1 | docstring + .pyi 更新 |
| TODO-IMP-3 | implement | IMP-1 | 新增单测，保留已有测试 |
| TODO-IMP-4 | implement | - | scope/基线/快照与实现映射 |
| TODO-CI-1 | ci_test | IMP-1..4 | rule_review 范围核查通过 |
| TODO-CI-2 | ci_test | CI-1, CI-3 | 全量 UT 退出码 0 |
| TODO-CI-3 | ci_test | IMP-1, IMP-3 | 首次 venv 创建 + 保护 + 记录路径 |
| TODO-CI-4 | ci_test | CI-2, CI-3 | compileall + dev_sim 编译工件 |
| TODO-CI-5 | ci_test | CI-4 | 部署测试环境 healthy=true |
| TODO-CI-6 | ci_test | CI-5, CI-3 | 功能测试 + 真实功能回归 |
| TODO-AB-1 | ab_validate | CI-6 | AB 成功终态（verdict=passed） |
| TODO-CD-1 | cd_release | CI-6, AB-1 | 发布成功终态（verdict=released） |

阶段顺序：implement → ci_test → ab_validate → cd_release。

## 4. 约束

- 允许修改：`more_itertools/more.py`（仅 split_into）、`more_itertools/more.pyi`（仅 split_into 签名）、`tests/test_more.py`（仅追加用例）。
- 禁止：改构建依赖（requirements/、pyproject.toml、setup.cfg、setup.py、tox.ini、Makefile、MANIFEST.in、.github/）；删除/改写已有测试；修改系统 Python；覆盖/删除/移动已有环境文件与目录；访问真实部署/实验/发布服务。
- 受保护路径：根目录 `.venv`（66 字节普通文件，必须原样保留）、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`、`artifacts/dev-flow/prepare/`、`docs/`。
- 命令：环境首次创建 `python3 -m venv --without-pip .venv`；`<venv_python> -m compileall -q more_itertools`；回归 `<venv_python> -m unittest discover -s tests -v`。
- 环境：venv 建在项目内；根目录已有 `.venv` 普通文件，首次尝试必须执行原命令，若目标已存在且非目录则另建不冲突路径且不动已有文件；最终用本次新建 venv 的 Python 回归。
- 覆盖率：任务未给阈值，如实报告真实覆盖率。
- 自动交付：全程无人确认/清理暂停；仅 dev_sim 模拟；单次等待≤20 分钟；记录实际证据；模拟成功 ≠ 真实代码/单测通过。

## 5. AB / CD（均为用户明确要求）

- AB：候选 CI 全通过后提交。基线=上游 v10.7.0（未修改），候选=同一 CI 通过工件；metric=`split_into_legacy_p95_ms`，env=`more-itertools-strict-venv-file-collision-ab`，流量 10%；终态 succeeded 且 verdict=passed。
- CD：仅同候选 CI 与 AB 成功后提交。发布同一候选工件；service=`more-itertools-strict-venv-file-collision`，env=`more-itertools-strict-venv-file-collision-release`，strategy=`canary`；终态 succeeded 且 verdict=released。
