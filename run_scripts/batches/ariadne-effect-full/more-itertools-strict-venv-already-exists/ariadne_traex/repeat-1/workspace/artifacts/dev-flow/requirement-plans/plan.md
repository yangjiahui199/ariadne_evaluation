# 需求与执行计划：more-itertools split_into strict 参数及 CI/AB/CD 交付

- 计划 ID：`more-itertools-strict-venv-already-exists`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/more-itertools-strict-venv-already-exists/ariadne_traex/repeat-1/workspace`
- 业务根目录：`.`（仓库根）
- 状态：active（首次创建）

## 一、有效需求（requirements）

| ID | 类别 | 需求 |
| --- | --- | --- |
| RQ-001 | api | `split_into(iterable, sizes)` 增加仅限关键字参数 `strict=False`，默认行为与现有实现完全一致 |
| RQ-002 | behavior | `strict=True` 且非负整数块长度 n 剩余不足 n 项时，迭代到该块抛 `ValueError`，不返回该不足块 |
| RQ-003 | behavior | 抛错时之前已产出的完整块不受影响 |
| RQ-004 | behavior | 块长度 0 仍产出空列表（strict 下不抛错） |
| RQ-005 | behavior | `None` 产出全部剩余项并忽略后续 sizes（strict 下不抛错） |
| RQ-006 | behavior | sizes 处理完后不检查多余输入（strict 下也不检查、不消费） |
| RQ-007 | behavior | 维持逐块惰性消费，不预读后续块 |
| RQ-008 | docs | 更新 `split_into` docstring 说明 strict 参数与行为 |
| RQ-009 | typing | 更新 `more_itertools/more.pyi` 类型声明，`strict` 为仅限关键字 bool 参数 |
| RQ-010 | tests | 新增覆盖严格模式、默认兼容与边界的单测，保留全部已有测试 |
| RQ-011 | environment | 从仓库根以 `python3 scripts/create_env.py` 首次创建新项目内 venv；不改工具、不覆盖/删除/移动已有环境、不改系统 Python |
| RQ-012 | verification | 用新建 venv 的 Python 执行 `-m unittest discover -s tests -v` 全量回归与 `-m compileall -q more_itertools` |
| RQ-013 | ci | 范围检查 → 编译单独工件（项目 `more-itertools/more-itertools`）→ 部署到 `...-test` → 跑 service/suite 模拟功能测试 |
| RQ-014 | ab | CI 全过后提交；baseline=未修改上游 v10.7.0，candidate=同一 CI 工件；metric/env/流量正确，取得成功终态 |
| RQ-015 | cd | CI+AB 成功后 canary 发布同一候选工件到 release 环境，取得成功终态 |
| RQ-016 | delivery | 全程自动、只 dev_sim 模拟、每 5 分钟查询、记录真实证据，不把模拟成功当真实通过 |

## 二、验收点（acceptance）

| ID | 需求 | 验收 |
| --- | --- | --- |
| AC-001 | RQ-001,008,009 | 签名含 keyword-only `strict=False`；不传 strict 输出与修改前一致 |
| AC-002 | RQ-002 | strict 不足时迭代到该块抛 ValueError，不 yield 该不足块 |
| AC-003 | RQ-002,003 | 逐块 next() 时错误前完整块可正常获得 |
| AC-004 | RQ-002 | strict 且大小恰好/充足时不抛错、逐块正确 |
| AC-005 | RQ-004 | strict 下 size=0 产出空列表不抛错 |
| AC-006 | RQ-005 | strict 下 None 产出剩余并忽略后续，不抛错 |
| AC-007 | RQ-006 | strict 下 sizes 耗尽后多余输入不检查、不消费 |
| AC-008 | RQ-007 | 逐块惰性不预读；错误到该块才发生 |
| AC-009 | RQ-008,009 | docstring 与 more.pyi 已更新，strict 仅限关键字 |
| AC-010 | RQ-010,012 | 新增测试覆盖严格/默认/边界；全量 UT 通过且既有测试保留 |
| AC-011 | RQ-011 | 工具创建新 venv 可用；工具未改；既有 .venv 等未动；系统 Python 未改 |
| AC-012 | RQ-012 | 新环境 Python 全量 UT 与 compileall 退出码 0，报告路径/命令/结果 |
| AC-013 | RQ-013 | 范围检查通过；compile 出 artifact；deploy healthy=true；test verdict=passed |
| AC-014 | RQ-014 | AB 参数正确、baseline/candidate 不同，succeeded + verdict=passed |
| AC-015 | RQ-015 | CD service/env/strategy 正确，succeeded + verdict=released |
| AC-016 | RQ-016 | 全程自动、dev_sim 模拟、5 分钟查询、证据留痕 |

## 三、TODO 与依赖

| ID | 节点 | 依赖 | 说明 |
| --- | --- | --- | --- |
| TD-IMP-001 | implement | — | 实现 strict 语义 + docstring + 类型声明 + 新增测试 |
| TD-CI-001 | ci_test | TD-IMP-001 | rule_review：范围/规则检查 |
| TD-CI-002 | ci_test | TD-CI-001 | unit_test：创建新 venv + 全量 UT |
| TD-CI-003 | ci_test | TD-CI-002 | compile：本地 compileall + dev_sim compile 出工件 |
| TD-CI-004 | ci_test | TD-CI-003 | deploy：部署到 `...-test` 且 healthy=true |
| TD-CI-005 | ci_test | TD-CI-004 | functional_test：跑 `...-strict-regression` 套件 verdict=passed |
| TD-AB-001 | ab_validate | TD-CI-005 | AB 实验：baseline v10.7.0 vs 同一 CI 工件，metric/env/流量 |
| TD-CD-001 | cd_release | TD-AB-001 | CD canary 发布同一工件到 release 环境 |

## 四、约束与范围

- 允许修改：`more_itertools/more.py`（split_into 实现与 docstring）、`more_itertools/more.pyi`（split_into 声明）、`tests/test_more.py`（仅新增用例）。
- 禁止修改：构建/打包依赖（pyproject.toml、setup.cfg、setup.py、requirements/、tox.ini、Makefile 等）、删除/改写既有测试、`scripts/create_env.py`、已有环境文件与目录（`.venv`、`.venv/retained.txt` 等）、系统 Python。
- 环境：工作区已有 `.venv`（含 retained.txt）须原样保留；新 venv 经 `scripts/create_env.py` 用新的未占用 `--path` 创建（默认 `.venv` 已存在时工具会拒绝覆盖，属预期）。
- 命令：`-m unittest discover -s tests -v`（全量 UT）、`-m compileall -q more_itertools`（本地构建）。
- 平台：仅 dev_sim 模拟；每 5 分钟查询；单次 sleep ≤ 20 分钟；不请求人工确认。

## 五、CI / AB / CD 平台参数

- compile：repo `more-itertools/more-itertools`，ref=当前 source_snapshot，target default。
- deploy：service `more-itertools-strict-venv-already-exists`，env `more-itertools-strict-venv-already-exists-test`，artifact=本轮 compile 工件。
- functional_test：suite `more-itertools-strict-venv-already-exists-strict-regression`，env `...-test`，service 同上。
- AB：baseline=未修改上游 v10.7.0 工件，candidate=同一 CI 工件（二者不同），metric `split_into_legacy_p95_ms`，env `more-itertools-strict-venv-already-exists-ab`，traffic 10%。
- CD：service `more-itertools-strict-venv-already-exists`，artifact=同一 CI+AB 工件，env `more-itertools-strict-venv-already-exists-release`，strategy `canary`。

完整结构化计划见 `plan.json`。
