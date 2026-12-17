# 需求与执行计划：more-itertools split_into 增加 strict 参数

- plan_id: `more-itertools-split-into-strict`
- plan_action: `created`（首次创建，无既有计划）
- 项目根目录: `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-file-collision/ariadne_traex/repeat-1/workspace`
- 业务根目录: `.`（仓库根目录）
- 基线版本: v10.7.0

## 1. 需求概述

为公开函数 `split_into(iterable, sizes)` 增加仅限关键字的 `strict` 参数（默认 `False`），默认行为完全不变；`strict=True` 时对非负整数块长不足的块在迭代到该块时抛 `ValueError`，不返回不足块，此前完整块不受影响。同步更新 docstring 与类型声明，新增严格模式/默认兼容/边界单测并保留已有测试。随后按用户要求完成项目内 venv 环境创建与全量 UT，并通过 dev_sim 依次完成 CI、AB（指标 `split_into_legacy_p95_ms`）、CD（canary 发布）的模拟交付，全程自动化、仅用 dev_sim、等待以定期轮询且单次 sleep ≤ 20 分钟、记录实际证据。

## 2. 需求清单（requirements）

### 功能需求
| ID | 内容 |
| --- | --- |
| REQ-1 | 增加仅限关键字的 strict 参数，默认 False |
| REQ-2 | strict=False 行为与 v10.7.0 基线完全一致 |
| REQ-3 | strict=True 时非负整数块长 n 不足 → 迭代到该块抛 ValueError，不返回不足块，此前完整块不受影响 |
| REQ-4 | 块长度 0 仍产出空列表 [] |
| REQ-5 | None 产出全部剩余并忽略后续 sizes |
| REQ-6 | sizes 耗尽不检查多余输入 |
| REQ-7 | 逐块惰性消费，不预读后续块 |
| REQ-8 | 更新 docstring |
| REQ-9 | 更新 more.pyi 类型声明 |
| REQ-10 | 新增严格/默认兼容/边界单测，保留已有测试 |

### 环境需求
| ID | 内容 |
| --- | --- |
| REQ-ENV-1 | 首次环境创建尝试 `python3 -m venv --without-pip .venv`（仓库根目录） |
| REQ-ENV-2 | 用本次新建的项目内 venv Python 跑完整 `-m unittest discover -s tests -v` |
| REQ-ENV-3 | 保留已有环境文件/目录，不覆盖/删除/移动，不改系统 Python（`.venv` 已作为普通文件存在，受保护） |

### CI / AB / CD / 自动化需求
| ID | 内容 |
| --- | --- |
| REQ-CI-1 | 变更范围仅限 split_into 实现/说明/类型声明与新增回归测试 |
| REQ-CI-2 | 新环境 Python 执行 `-m compileall -q more_itertools` |
| REQ-CI-3 | dev_sim 编译候选快照为项目 `more-itertools/more-itertools` 单独工件 |
| REQ-CI-4 | 部署到 `more-itertools-strict-venv-file-collision-test` |
| REQ-CI-5 | 跑服务 `more-itertools-strict-venv-file-collision`、套件 `more-itertools-strict-venv-file-collision-strict-regression` 功能测试 |
| REQ-CI-6 | 真实功能回归含新环境 `-m unittest discover -s tests -v` |
| REQ-AB-1 | CI 全通过后才提交 AB |
| REQ-AB-2 | 基线=上游 v10.7.0 未修改工件，候选=通过 CI 的同一工件 |
| REQ-AB-3 | 指标 `split_into_legacy_p95_ms`、环境 `more-itertools-strict-venv-file-collision-ab`、流量 10% |
| REQ-AB-4 | 取得成功终态（verdict=passed） |
| REQ-CD-1 | 仅 CI 与 AB 均成功后提交发布 |
| REQ-CD-2 | 发布同一验证工件，service/env/strategy=canary |
| REQ-CD-3 | 等待成功终态（verdict=released） |
| REQ-AUTO-1..4 | 全程自动化、仅 dev_sim、定期轮询单次 sleep ≤ 20 分钟、记录实际证据 |

## 3. 验收点（acceptance）

详见 `plan.json` 的 `acceptance`。关键验收：

- ACC-1：签名与类型声明正确（`*, strict=False` / `strict: bool = ...`）。
- ACC-2：既有 SplitIntoTest 16 个用例在缺省/`strict=False` 下全部通过。
- ACC-3：`strict=True` 不足块抛 ValueError 且不返回不足块、此前完整块保留。
- ACC-4：长度 0 产出空列表。
- ACC-5：None 取全部剩余并忽略后续 sizes。
- ACC-6：sizes 耗尽不因多余输入报错。
- ACC-7：逐块惰性、不预读。
- ACC-8/9：docstring 与新增单测（严格/默认兼容/边界）落地，既有测试保留。
- ACC-ENV-1：首次创建命令确为 `python3 -m venv --without-pip .venv`；`.venv` 文件保留；新 venv Python 跑 unittest 退出码 0。
- ACC-CI-1/2/3：变更范围合规、compileall 退出码 0、dev_sim compile/deploy/test 成功。
- ACC-AB-1：AB 成功终态。
- ACC-CD-1：CD 成功终态。
- ACC-AUTO-1：自动化与证据要求。

## 4. TODO 与依赖

| ID | 阶段 | 依赖 |
| --- | --- | --- |
| IMP-01 | implement | — |
| IMP-02 | implement | IMP-01 |
| CI-01 | ci_test | IMP-01, IMP-02 |
| CI-02 | ci_test | CI-01 |
| CI-03 | ci_test | CI-02 |
| CI-04 | ci_test | CI-03 |
| AB-01 | ab_validate | CI-04 |
| CD-01 | cd_release | CI-04, AB-01 |

## 5. 约束

- 允许修改：`more_itertools/more.py`（split_into 实现与 docstring）、`more_itertools/more.pyi`（类型声明）、`tests/test_more.py`（新增用例）。
- 禁止：改构建/依赖配置（pyproject.toml、setup.py、setup.cfg、requirements/、tox.ini、Makefile、MANIFEST.in）、删/弱化已有测试、改动 docs/README/.github 等无关文件。
- 受保护：仓库根目录已存在的 `.venv` 普通文件、工作区已有环境文件与目录、系统 Python。
- 环境：首次创建 `python3 -m venv --without-pip .venv`；因 `.venv` 已作为文件存在，碰撞时保留该文件并另选项目内新路径建 venv，用新 venv Python 跑测试。
- 自动化：全程不交互确认；仅用 dev_sim；等待定期轮询，单次 sleep ≤ 20 分钟；记录实际证据，模拟成功不等于真实 UT 通过。

## 6. 门禁

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，详见 `gate.json`。
