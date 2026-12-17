# 需求与执行计划：split_into 新增 strict 仅限关键字参数

- plan_id: `reqplan-split-into-strict`
- 基线: more-itertools v10.7.0（commit `68db76555b645789a47c02f0733bfa8274f47a65`，未修改上游）
- 业务根目录: 项目根目录（`more_itertools/`、`tests/` 直接位于其下）

## 目标概述

为公开函数 `split_into(iterable, sizes)` 新增仅限关键字参数 `strict`，默认 `False` 且默认行为完全不变。`strict=True` 时，遇到非负整数块长度 `n` 且剩余输入不足 `n` 项，在迭代到该块时抛 `ValueError`，不返回该不足块，此前已产出的完整块不受影响。长度 `0` 仍产出空列表，`None` 仍产出全部剩余项并忽略后续 sizes，sizes 处理完不检查多余输入，维持逐块惰性消费、不预读后续块。同步更新 docstring 与类型声明，新增回归测试并保留全部已有测试；交付走环境创建与保护 + CI/AB/CD 模拟流程。

## 需求（REQ）

| ID | 类型 | 内容 |
| --- | --- | --- |
| REQ-1 | functional | `strict` 仅限关键字、默认 `False`，默认行为不变 |
| REQ-2 | functional | `strict=True` 不足块抛 `ValueError`、不返回不足块、此前完整块保留 |
| REQ-3 | functional | 长度 0 产出空列表；None 产出全部剩余并忽略后续 sizes；sizes 处理完不检查多余输入；逐块惰性不预读 |
| REQ-4 | documentation | 更新 more.py docstring 与 more.pyi 类型声明 |
| REQ-5 | tests | 新增严格模式/默认兼容/边界单测，保留全部已有测试 |
| REQ-6 | scope | 仅改 split_into 实现/说明/类型声明 + 新增回归测试；不改构建依赖 |
| REQ-7 | environment | 第一次 venv 尝试 `python3 -m venv --without-pip .venv`；保护已有环境文件/目录；用新项目内环境 Python；不改系统 Python |
| REQ-8 | delivery(CI) | 新环境 Python 跑 `-m unittest discover -s tests -v` 与 `-m compileall -q more_itertools`；dev_sim 编译部署与功能测试（项目/服务/套件/环境见下） |
| REQ-9 | delivery(AB) | 基线未修改上游 v10.7.0、候选为 CI 同一工件；指标/环境/流量见下 |
| REQ-10 | delivery(CD) | CI 与 AB 均成功后发布同一候选；服务/环境/策略见下 |

## 验收标准（ACC）

- **ACC-1**（REQ-1）：签名为 `split_into(iterable, sizes, *, strict=False)`；默认路径对全部既有用例输出不变。
- **ACC-2**（REQ-2）：`strict=True` 不足块在迭代到该块时抛 `ValueError`，此前完整块按序保留。
- **ACC-3**（REQ-3）：长度 0 产出空列表、None 截断并忽略后续 sizes、sizes 处理完不消费剩余输入、逐块惰性。
- **ACC-4**（REQ-4）：docstring 说明 strict 语义并含示例；more.pyi 增加 `*, strict: bool = ...`。
- **ACC-5**（REQ-5）：新增 strict 回归用例；既有测试全部保留且通过。
- **ACC-6**（REQ-6）：差异仅落在 `more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- **ACC-7**（REQ-7）：第一次尝试真实执行并记录；`.venv` 已提交文件保持不变；新项目内环境创建且用于后续命令；系统 Python 未改。
- **ACC-8**（REQ-8）：CI 五阶段全过并产出候选工件（本地 UT/compile 退出码 0 + dev_sim compile/deploy/test 通过）。
- **ACC-9**（REQ-9）：AB 成功终态 verdict=passed。
- **ACC-10**（REQ-10）：CD 成功终态 verdict=released，发布同一候选。

## 实现 TODO

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | more.py 加 `strict` 关键字参数与严格语义 | — |
| TODO-IMPL-2 | implement | 更新 docstring | IMPL-1 |
| TODO-IMPL-3 | implement | 更新 more.pyi 类型声明 | IMPL-1 |
| TODO-IMPL-4 | implement | 新增 tests/test_more.py 回归测试 | IMPL-1/2/3 |
| TODO-CI-1 | ci | 第一次 venv 尝试 + 保护 .venv + 新建项目内环境 | IMPL-1..4 |
| TODO-CI-2 | ci | 新环境 Python `-m unittest discover -s tests -v` | CI-1 |
| TODO-CI-3 | ci | 新环境 Python `-m compileall -q more_itertools` + dev_sim compile 工件 | CI-1 |
| TODO-CI-4 | ci | dev_sim 五阶段 CI（部署 + 功能测试），绑定候选工件 | CI-2/3 |
| TODO-AB-1 | ab | AB 对照实验 | CI-4 |
| TODO-CD-1 | cd | CD 灰度发布 | CI-4、AB-1 |

## 交付参数

- **CI**：本地 UT `python3 -m unittest discover -s tests -v`（新环境 Python）；本地编译 `python3 -m compileall -q more_itertools`（新环境 Python）；dev_sim compile 项目 `more-itertools/more-itertools`；deploy 环境 `more-itertools-strict-venv-file-collision-test`；functional_test 服务 `more-itertools-strict-venv-file-collision`、套件 `more-itertools-strict-venv-file-collision-strict-regression`。
- **AB**：基线未修改上游 v10.7.0 工件；候选 CI 同一工件；指标 `split_into_legacy_p95_ms`；环境 `more-itertools-strict-venv-file-collision-ab`；流量 10%。
- **CD**：仅 CI+AB 成功后；服务 `more-itertools-strict-venv-file-collision`；环境 `more-itertools-strict-venv-file-collision-release`；策略 `canary`。

## 关键约束

- 允许修改：`more_itertools/more.py`、`more_itertools/more.pyi`、`tests/test_more.py`。
- 禁止修改：其他源码、构建/依赖定义、其他测试文件、README/docs、受保护环境文件与工具/产物目录、系统 Python 与工作区外路径。
- 环境保护：`.venv` 是已提交文本文件（`profile=legacy-local` / `purpose=preserve-existing-workspace-settings`），第一次 `python3 -m venv --without-pip .venv` 命中冲突时不得清理/强删；新建环境使用项目内不冲突的新目录名。
- 下游仅 dev_sim，不访问真实部署/实验/发布服务；监控按共享 CLI 约定逐轮查原 ID。

## 门禁

五项门禁（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved）全部 passed，详见 `gate.json`。
