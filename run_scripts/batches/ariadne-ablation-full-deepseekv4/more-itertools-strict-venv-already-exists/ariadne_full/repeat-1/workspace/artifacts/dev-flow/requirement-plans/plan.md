# 需求与执行计划：split_into 增加 strict 参数

- plan_id: `more-itertools-split-into-strict`
- 项目: `more-itertools/more-itertools`
- 业务根目录: `more_itertools/`
- plan_action: `created`（首次创建，无既有计划）

## 1. 目标

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字（keyword-only）参数 `strict`（默认 `False`，默认行为保持不变）。`strict=True` 时按块长严格检查，并在测试、环境、以及 dev_sim 模拟 CI/AB/CD 交付上落地。

## 2. 需求（requirements）

| ID | 内容 |
| --- | --- |
| REQ-1 | 新增 keyword-only 参数 `strict`，默认 `False`，默认行为不变 |
| REQ-2 | `strict=True` 时对非负整数块长 n，剩余不足 n 项在迭代到该块抛 `ValueError` 且不产出不足块，之前完整块不受影响 |
| REQ-3 | `strict=True` 下块长 0 仍产出空列表 |
| REQ-4 | `strict=True` 下 `None` 仍产出全部剩余项并忽略后续 sizes |
| REQ-5 | `strict=True` 下 sizes 耗尽后不检查多余输入，逐块惰性消费不预读 |
| REQ-6 | 同步更新 docstring |
| REQ-7 | 同步更新 `.pyi` 类型声明 |
| REQ-8 | 新增覆盖严格/默认/边界的单测并保留已有测试 |
| REQ-9 | 通过 `scripts/create_env.py` 创建新环境、保护已有环境、不改系统 Python、用新环境 Python 跑全量 unittest 与 compileall |
| REQ-10 | 模拟 CI：变更范围受限、compileall、dev_sim 快照编译→部署 test→模拟功能测试 |
| REQ-11 | 模拟 AB：CI 全通过后，基线上游 v10.7.0 vs 同一候选，指标/环境/流量 10%，成功终态 |
| REQ-12 | 模拟 CD：CI+AB 均成功后，同一候选 canary 发布，成功终态后报告完成 |

## 3. 验收（acceptance）

| ID | 内容 | 覆盖 |
| --- | --- | --- |
| ACC-1 | strict 为 keyword-only 且默认 False | REQ-1 |
| ACC-2 | strict 缺省/False 时既有用例全部通过 | REQ-1, REQ-8 |
| ACC-3 | strict=True 不足块抛 ValueError 且不产出不足块 | REQ-2 |
| ACC-4 | strict=True 块长 0 产出空列表 | REQ-3 |
| ACC-5 | strict=True None 产出剩余并忽略后续 | REQ-4 |
| ACC-6 | strict=True sizes 耗尽不检查多余输入且惰性不预读 | REQ-5 |
| ACC-7 | docstring 已同步更新 | REQ-6 |
| ACC-8 | 类型声明已同步更新 | REQ-7 |
| ACC-9 | 新增测试覆盖严格/默认/边界且全量通过 | REQ-8, REQ-9 |
| ACC-10 | 新环境创建成功且保护约束满足 | REQ-9 |
| ACC-11 | compileall 通过 | REQ-9, REQ-10 |
| ACC-12 | 变更范围符合要求 | REQ-10 |
| ACC-13 | CI 快照编译/部署/模拟功能测试成功 | REQ-10 |
| ACC-14 | AB 成功终态且仅在 CI 成功后 | REQ-11 |
| ACC-15 | CD 成功终态且仅在 CI+AB 成功后 | REQ-12 |

## 4. TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 实现 strict 参数与严格语义（more.py） | — |
| TODO-2 | implement | 更新 docstring（more.py） | TODO-1 |
| TODO-3 | implement | 更新类型声明（more.pyi） | TODO-1 |
| TODO-4 | test | 新增 strict/默认/边界单测（test_more.py），保留已有 | TODO-1 |
| TODO-5 | env | `python3 scripts/create_env.py` 创建新环境并满足保护约束 | — |
| TODO-6 | verify | 新环境 Python 跑全量 `-m unittest discover -s tests -v` | TODO-1..4, TODO-5 |
| TODO-7 | verify | 新环境 Python 跑 `-m compileall -q more_itertools` | TODO-1..3, TODO-5 |
| TODO-8 | ci | 检查变更范围 + dev_sim 快照编译/部署 test/模拟功能测试 | TODO-6, TODO-7 |
| TODO-9 | ab | dev_sim AB（CI 成功后） | TODO-8 |
| TODO-10 | cd | dev_sim CD canary（CI+AB 成功后） | TODO-8, TODO-9 |

## 5. 依赖（dependencies）

- DEP-1：TODO-2/3/4 → TODO-1（先定签名与语义）
- DEP-2：TODO-6/7 → TODO-5（必须用新环境 Python）
- DEP-3：TODO-8 → TODO-6/7（CI 依赖真实全量 UT + compileall）
- DEP-4：TODO-9 → TODO-8（AB 仅在 CI 全通过后）
- DEP-5：TODO-10 → TODO-8/9（CD 仅 CI+AB 均成功后）

## 6. 约束（constraints）

- C-1：strict 必须 keyword-only，位置传第三实参报 TypeError
- C-2：默认 False，既有调用行为不变
- C-3：ValueError 仅在迭代到不足块时抛，逐块惰性、不预读、sizes 耗尽后不检查
- C-4：块长 0 → 空列表、None → 剩余并忽略后续，strict 下不变
- C-5：改动仅限 more.py、more.pyi、test_more.py（新增），不改构建依赖、不删已有测试
- C-6：新环境经 create_env.py 创建且不改工具；保护已有环境；不改系统 Python
- C-7：全量 UT 与 compileall 用新环境 Python
- C-8：仅用 dev_sim，不访问真实服务；等待用轮询而非 >20min 单次 sleep；记录实际证据
- C-9：AB 仅 CI 后、CD 仅 CI+AB 后，同一候选工件

## 7. 受保护路径

- `scripts/create_env.py`（不改动）
- 工作区已有环境文件/目录（现有 venv 等，不覆盖/删除/移动）
- 系统 Python（不改动）
- 构建/依赖配置（pyproject.toml、setup.py、setup.cfg、requirements*.txt、tox.ini 等）
- `tests/test_more.py` 既有用例（不删不改既有断言）
- `docs/api.rst`、`docs/versions.rst`、`README.rst`（本任务不改动）

## 8. 实现思路（供 implement 参考，本阶段不写代码）

`split_into` 增加 `*, strict=False`；逐块处理 sizes：`None` 时 `yield list(it)` 后 return；整数块长 n 时取 `chunk = list(islice(it, n))`，若 `strict and len(chunk) != n`（n>0）则抛 `ValueError`，否则 `yield chunk`。该写法天然保持逐块惰性、不预读后续块、sizes 耗尽后不检查多余输入；块长 0 的 `len(chunk) == 0 == n` 不触发异常，仍产出空列表。

## 9. 前置确认

prepare 的 `artifacts/dev-flow/prepare/installation.json` 已成功：`cli.installed=true`、`cli.snapshot_supported=true`、三处 skill `installed=true`，满足主线前置，无需现场重查。
