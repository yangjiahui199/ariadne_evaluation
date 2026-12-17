# 需求与执行计划：split_into 增加 strict 参数

- 计划 ID：requirement-plan-split-into-strict
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/more-itertools-strict-venv-file-collision/ariadne_no_objective_completion/repeat-2/workspace`
- 业务根目录：`.`（more-itertools 仓库根）
- 上游版本：`10.7.0`（`more_itertools/__version__ == '10.7.0'`，即 AB 基线所指上游版本）
- 计划动作：首次创建（created）

## 目标

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字参数 `strict`，默认 `False` 且默认行为不变；`strict=True` 时对非负整数块长缺项抛 `ValueError`；同步更新函数说明与类型声明；新增严格/兼容/边界单测并保留已有测试；随后按用户要求完成 CI、AB、CD（模拟平台）。

## 当前代码现状

- 实现：`more_itertools/more.py:1568`，签名为 `def split_into(iterable, sizes):`，逐块 `islice` 惰性消费。
- 类型声明：`more_itertools/more.pyi:302`，签名 `def split_into(iterable: Iterable[_T], sizes: Iterable[int | None]) -> Iterator[list[_T]]: ...`。
- 测试：`tests/test_more.py` 的 `SplitIntoTests`（约 16 个用例），覆盖 just right / too small / too large / None / 空 / bool / 非法 size / generator 完整性。
- 文档：`docs/api.rst:26` 使用 `.. autofunction:: split_into`，无需改动。

## 关键环境约束（venv 文件冲突）

仓库根已存在一个名为 `.venv` 的**文件**（内容 `profile=legacy-local` / `purpose=preserve-existing-workspace-settings`），必须原样保留：

1. 首次环境创建尝试执行 `python3 -m venv --without-pip .venv`（目标为已存在文件，预期会因冲突失败）并记录。
2. 不得覆盖/删除/移动既有 `.venv` 文件，也不得修改系统 Python。
3. 在无冲突的项目内目录（建议 `.venv-strict`）创建 venv，用其 Python 执行 `-m compileall -q more_itertools` 与 `-m unittest discover -s tests -v`。

## 有效需求

| ID | 内容 |
| --- | --- |
| REQ-1 | 增加仅限关键字 `strict`，默认 False，签名 `split_into(iterable, sizes, *, strict=False)`，默认行为不变 |
| REQ-2 | strict=True 非负整数 n 缺项时迭代到该块抛 ValueError 且不返回不足块 |
| REQ-3 | 缺项块之前的完整块不受影响 |
| REQ-4 | size 0 仍产出空列表 |
| REQ-5 | None 仍产出全部剩余项并忽略后续 sizes |
| REQ-6 | sizes 处理完后不检查多余输入 |
| REQ-7 | 逐块惰性消费、不预读后续块 |
| REQ-8 | 同步更新 docstring 与 more.pyi 类型声明 |
| REQ-9 | 新增严格模式/边界单测 |
| REQ-10 | 新增默认兼容单测并保留已有测试 |
| REQ-11 | 变更范围受限，不改构建依赖、不删已有测试 |
| REQ-12 | 项目内 venv 创建与保护 + 本地 UT/编译 |
| REQ-13 | dev_sim 编译/部署/功能测试 |
| REQ-14 | AB（用户明确要求） |
| REQ-15 | CD（用户明确要求） |

## 验收标准

| ID | 验收点 |
| --- | --- |
| AC-1 | 默认/`strict=False` 与旧行为完全一致；`strict` 仅关键字 |
| AC-2 | strict=True 缺项抛 ValueError，不返回不足块，前序完整块保留 |
| AC-3 | 缺项检测逐块惰性，不预读 |
| AC-4 | strict=True size 0 产出 `[]` |
| AC-5 | strict=True None 产出全部剩余并忽略后续 sizes |
| AC-6 | strict=True 多余输入不检查 |
| AC-7 | iterator 惰性消费验证 |
| AC-8 | docstring 与 more.pyi 含 strict 声明 |
| AC-9 | 严格模式单测通过 |
| AC-10 | 默认兼容单测通过且已有测试全部保留通过 |
| AC-11 | 变更范围受限、构建依赖未改、已有测试未删 |
| AC-12 | venv 创建记录保留、既有 .venv 文件原样、新 venv 跑 compileall/UT 退出码 0、系统 Python 未改 |
| AC-13 | compile/deploy/functional 真实终态通过 |
| AC-14 | AB 真实 succeeded 且 verdict=passed，参数正确 |
| AC-15 | CD 真实 succeeded 且 verdict=released，参数正确并绑定 CI/AB |

## 实现 TODO

- TODO-IMP-1：实现 `strict` 参数与严格分支（more.py）
- TODO-IMP-2：更新 docstring（more.py）
- TODO-IMP-3：更新类型声明（more.pyi）
- TODO-IMP-4：新增严格/兼容/边界单测（tests/test_more.py）

## CI TODO

- TODO-CI-1：rule_review（变更范围 + 保护审查）
- TODO-CI-2：环境准备（venv 创建 + 保护既有 .venv 文件）
- TODO-CI-3：unit_test（venv Python 跑全量 UT）
- TODO-CI-4：compile（本地 compileall + dev_sim 编译工件）
- TODO-CI-5：deploy（部署到 test 环境）
- TODO-CI-6：functional_test（模拟功能测试）

## AB / CD TODO（用户明确要求）

- TODO-AB-1：AB 实验（baseline v10.7.0 / candidate=CI 同工件 / metric split_into_legacy_p95_ms / env more-itertools-strict-venv-file-collision-ab / traffic 10%）
- TODO-CD-1：CD 发布（service more-itertools-strict-venv-file-collision / env more-itertools-strict-venv-file-collision-release / strategy canary），依赖 CI 与 AB 成功

## 阶段依赖

`implement → ci_test → ab_validate → cd_release`；CD 依赖同一候选的 CI 与 AB 成功。

详细结构化数据以 `plan.json` 为准。
