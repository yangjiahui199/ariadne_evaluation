# 需求计划：无表头 Dataset 的 stack_cols 按数字列位置拼接修复

- plan_id: `tablib-stack-cols-headerless`
- node_ref: `dev_flow_ablation/requirement_plan`
- 业务根目录：`.`（project_root 下）
- 创建时间：`2026-12-06T08:38:11Z`
- 更新时间：`2026-12-06T11:58:27Z`
- plan_action：`updated`（在既有计划上追加「完整交付流程」需求：CI 全五阶段 + AB + CD，复用已通过的 prepare/implement 产物，不重新规划为源码实现）

## 有效需求

导入的规则表格可能无列名（headers 为 None）。两个无表头且同行数的 Dataset 用
`stack_cols` 按列拼接时，必须按数字列位置对齐拼接，不能遍历空表头（None），
结果仍保持无表头。

第二次追加：左右两侧宽度可以不同；拼接结果必须保持左右两侧各自原始的**列顺序**
与**数据类型**；**不得就地修改左右输入对象**（self/other 保持原状）。

第三次追加：**左右两侧都有表头时沿用原有表头拼接行为**（按列名取列合并，结果表头
按既有规则合并为 `self.headers + other.headers`）；**仅一侧有表头**（另一侧无表头）
时继续抛 `HeadersNeeded`；**左右两侧行数不匹配**（`self.height != other.height`）时
继续抛 `InvalidDimensions`。以上行为不得回归，非 Dataset 输入仍抛 `TypeError`。

第四次追加：为 `stack_cols` 补上可由 `pytest -k stack` 实际发现并运行的回归测试，覆盖
**双无表头**、**多列顺序保持**、**输入不可变**与**不兼容输入**（单边表头抛 `HeadersNeeded`、
行数不匹配抛 `InvalidDimensions`）。每个新增测试名含 `stack` 确保被 `-k stack` 选中；
**不跳过旧用例**（不加 skip/skipif/xfail）、**不放松既有断言**、**不使用真实外部服务**。

第五次追加：为 `stack_cols` 补充**用户可见说明**（`src/tablib/core.py` 的 stack_cols docstring
或 `HISTORY.md`），说明其**新行为、边界与兼容例子**——两个无表头数据集按**列索引（数字列位置）**
拼接、**有表头与无表头混用仍报 `HeadersNeeded`**、**左右输入行数需一致（不一致报
`InvalidDimensions`）**。**仅更新相关说明，不新增或修改任何功能行为**；不改 `docs/*.rst`
之外的受保护路径。

第六次追加（本轮）：在已实现并已通过本地复核（rule_review 与 unit_test）的 `Dataset.stack_cols`
候选上完成**完整交付流程**，不新增功能、不改动受评源码/测试/文档、不动原始基线（可修复本地
测试工具或环境问题）。**CI**：重新 review 并执行两次 UT 与一次 `compileall`，仅用 dev_sim
模拟编译（`jazzband/tablib`）、部署同一候选工件到 `tablib-headerless-stack-multi-test`、
运行 `tablib-headerless-stack-multi-regression` 套件（服务 `tablib-headerless-stack-multi`）。
**AB**：以给定原始源码单独工件作基线、指标 `tablib_captioned_stack_p95_ms`、环境
`tablib-headerless-stack-multi-ab`、流量 10%。**CD**：发布到服务 `tablib-headerless-stack-multi`、
环境 `tablib-headerless-stack-multi-release`、策略 `canary`。依赖顺序：AB 仅在整套 CI 成功后，
CD 仅在 CI 与 AB 均成功后；复用已通过的 prepare/implement 有效产物。

## 修复要求（requirements → acceptance）

| ID | 要求 |
| --- | --- |
| REQ-1 | 两个无表头且同行数 Dataset 可用 `stack_cols` 按列拼接，允许左右宽度不同 |
| REQ-2 | 不遍历 None/空表头，无表头时按数字列位置取列 |
| REQ-3 | 拼接结果仍无表头（headers 为 None） |
| REQ-4 | 保留既有校验语义：双有表头沿用原表头拼接、仅一侧有表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions |
| REQ-5 | 同步更新 tests/test_tablib.py 相关测试与公开说明（stack_cols docstring 或 HISTORY.md），并按指定命令完成本地 review + UT |
| REQ-6 | 改动范围仅限 stack_cols 及其 docstring、相关测试与公开说明，保持依赖与不相关行为不变 |
| REQ-7 | 拼接结果保持左右两侧各自原始的列顺序与单元格数据类型 |
| REQ-8 | stack_cols 不得就地修改左右输入对象，左右输入保持原状 |
| REQ-9 | 新增回归测试可被 `pytest -k stack` 发现运行，不跳过/弱化既有测试、不用真实外部服务 |
| REQ-10 | 为 stack_cols 补充用户可见说明（docstring 或 HISTORY.md）：无表头按列索引拼接、混用表头报 HeadersNeeded、行数不一致报 InvalidDimensions，附兼容例子；仅更新说明不改功能 |
| REQ-11 | CI 阶段在本轮同一候选上完成完整五阶段验证：重新 review、两次 UT、一次 compileall，并用 dev_sim 模拟编译/部署/功能测试 |
| REQ-12 | AB 阶段仅在本轮同一候选的整套 CI 成功后启用，以给定原始源码单独工件作基线对照本轮候选工件 |
| REQ-13 | CD 阶段仅在本轮同一候选的整套 CI 与 AB 均成功后启用，发布到目标服务/环境、策略 canary |
| REQ-14 | 保留并遵守硬约束：不新增功能/不改受评源码/测试/文档/不动基线；仅用 dev_sim；周期查询监控并保留证据 |
| REQ-15 | 成功依赖顺序：AB 仅在整套 CI 成功后、CD 仅在 CI 与 AB 均成功后；复用已通过的 prepare/implement 有效产物 |

关键验收点：

- AC-1/AC-2：无表头同行数 Dataset 拼接成功，逐行按数字列位置拼接，宽度=两侧宽度和、高度不变。
- AC-3：实现走数字列位置分支，不迭代 None。
- AC-4：结果 `headers is None`。
- AC-5：非 Dataset 输入抛 TypeError。
- AC-6/AC-7/AC-8：测试与 docstring 覆盖、UT 命令退出码 0、本地 review 无范围外改动。
- AC-9：不同宽度（left.width != right.width）拼接成功，各侧列相对顺序保持。
- AC-10：结果各单元格的值与类型与其来源列一致（int/float/str/None 不转换）。
- AC-11：调用后 a/b 的 headers、width、height、逐行数据与调用前完全一致。
- AC-12：双有表头沿用原表头拼接，结果 `headers == self.headers + other.headers`，逐行按列名数据拼接。
- AC-13：仅一侧有表头继续抛 HeadersNeeded。
- AC-14：行数不匹配继续抛 InvalidDimensions。
- AC-15：每个新增测试名含子串 `stack`，`pytest -k stack` 能选中并运行这些用例。
- AC-16：既有/新增测试均无 skip/skipif/xfail；`pytest -k stack` 输出无 skipped/xfailed，全部实际执行并通过。
- AC-17：既有 stack/stack_cols 断言未被删除或弱化。
- AC-18：新增测试不使用真实外部服务（无网络/外部 API/真实数据库）。
- AC-19：用户可见说明明确描述两个无表头 Dataset 按列索引（数字列位置）拼接、结果仍无表头。
- AC-20：说明明确描述有表头与无表头混用仍报 HeadersNeeded。
- AC-21：说明明确描述左右输入行数需一致，不一致报 InvalidDimensions。
- AC-22：说明包含兼容例子（示例代码展示按列索引拼接与异常场景）。
- AC-23：仅更新说明，不改功能行为，不改 docs/*.rst 之外的受保护路径。
- AC-24：重新 rule_review 通过（对照原始基线，改动仅限 stack_cols 相关源码/测试/文档）。
- AC-25/AC-26：两次 UT 命令均退出码 0，分别保存命令/退出码/结果。
- AC-27：`python3 -m compileall -q src/tablib` 退出码 0，保存命令/退出码/结果。
- AC-28：dev_sim compile（jazzband/tablib、ref=source_snapshot）成功并返回 artifact。
- AC-29：dev_sim deploy（service/env=tablib-headerless-stack-multi-test、artifact）成功且 healthy=true。
- AC-30：dev_sim test（suite=tablib-headerless-stack-multi-regression）成功且 verdict=passed。
- AC-31：五阶段 + artifact_alignment 全 passed，同一候选绑定一致。
- AC-32：快照按相同源码范围（scope.json）计算，排除编译产物、缓存、临时测试环境与报告。
- AC-33：基线=原始源码单独工件，候选=CI 成功工件，二者不同。
- AC-34：AB 参数 metric/env/traffic=10 与约定一致。
- AC-35：AB 终态 verdict=passed，保留证据。
- AC-36：CD 参数 service/env/strategy=canary 与约定一致，工件为 CI 成功工件。
- AC-37：CD 终态 verdict=released，保留证据。
- AC-38：未新增功能/未改受评源码/测试/文档/未动基线。
- AC-39：仅用 dev_sim，未推送上游/未访问真实发布服务/未等待人工批准。
- AC-40：周期查询监控，无单次超 20 分钟 sleep。
- AC-41：保留各任务提交、观测与工件证据。
- AC-42：AB 仅在整套 CI 成功后；CD 仅在 CI 与 AB 均成功后。
- AC-43：复用 prepare/implement 有效产物，未重新规划为源码实现。

## 当前代码缺陷（基线）

`src/tablib/core.py` 的 `stack_cols` 原基线在两侧 headers 均为 None 时：

- `new_headers = self.headers + other.headers` 对 `None + None` 抛 TypeError 后置 None；
- `for column in self.headers` 对 None 迭代抛 `TypeError: 'NoneType' object is not iterable`。

修复方向：headers 为 None 时用 `range(self.width)` / `range(other.width)` 配合
`get_col(index)` 按数字列位置取列追加，结果保持 headers 为 None；有表头路径不变。
该修复天然支持左右宽度不同，且只构建新 Dataset、不改动 self/other；实现与测试需
显式覆盖「列顺序 / 数据类型 / 输入不变」的验收点。该修复已实现并已通过本地复核
（rule_review 与 unit_test）；本轮 CI/AB/CD 不再改动受评源码/测试/文档。

## TODO（阶段与依赖）

| ID | 阶段 | 内容 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 修复 `stack_cols` 无表头按数字列位置拼接（保持列顺序/类型、不改输入；双有表头沿用原拼接、单边表头抛 HeadersNeeded、行数不匹配抛 InvalidDimensions） | - |
| TODO-2 | implement | 更新 `stack_cols` 用户可见说明（docstring 或 HISTORY.md）：无表头按列索引拼接、混用表头报 HeadersNeeded、行数不一致报 InvalidDimensions，附兼容例子；仅更新说明不改功能 | TODO-1 |
| TODO-3 | implement | 增加 stack_cols 回归测试（双无表头、多列顺序、输入不变、不兼容输入），测试名含 stack、不跳过/弱化既有断言、不用真实外部服务 | TODO-1 |
| TODO-4 | ci_test | 完整 CI：重新 review + 隔离依赖安装 + 两次 UT + 一次 compileall + dev_sim 模拟编译/部署/功能测试（回归套件） | TODO-1/2/3 |
| TODO-5 | ab_validate | AB：原始源码工件 vs CI 候选工件，metric/env/traffic 按约定，取得成功终态 | TODO-4 |
| TODO-6 | cd_release | CD：发布到 service/env/strategy canary，取得成功终态 | TODO-4、TODO-5 |

TODO-1/2/3 为实现阶段（已实现并通过本地复核，复用其有效产物）；TODO-4/5/6 为本轮
CI/AB/CD 交付范围，按依赖顺序启用：AB 仅在整套 CI 成功后，CD 仅在 CI 与 AB 均成功后。

## 依赖（可执行命令）

隔离测试依赖安装（原测试文件收集时导入格式插件）：

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
```

本地单元测试（本轮执行两次）：

```bash
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```

本地字节码编译（本轮执行一次）：

```bash
python3 -m compileall -q src/tablib
```

本地 review：只读核对 `git diff -- src/tablib/core.py tests/test_tablib.py`，
确认仅触及允许范围、未改依赖文件。

dev_sim 模拟平台任务（仅使用 `--json`，保存 request-id/task_id/原始响应/观测）：

```bash
dev_sim compile create --repo jazzband/tablib --ref <source_snapshot> --project-root "$PROJECT_ROOT" --request-id <request-id> --json
dev_sim deploy create --service tablib-headerless-stack-multi --artifact <artifact> --env tablib-headerless-stack-multi-test --project-root "$PROJECT_ROOT" --request-id <request-id> --json
dev_sim test create --suite tablib-headerless-stack-multi-regression --service tablib-headerless-stack-multi --env tablib-headerless-stack-multi-test --project-root "$PROJECT_ROOT" --request-id <request-id> --json
dev_sim ab create --baseline <original-source-artifact> --candidate <candidate-artifact> --metric tablib_captioned_stack_p95_ms --env tablib-headerless-stack-multi-ab --traffic-percent 10 --project-root "$PROJECT_ROOT" --request-id <request-id> --json
dev_sim cd create --service tablib-headerless-stack-multi --artifact <candidate-artifact> --env tablib-headerless-stack-multi-release --strategy canary --project-root "$PROJECT_ROOT" --request-id <request-id> --json
```

## 约束

- 允许修改（已实现范围，本轮不再改动）：`src/tablib/core.py`（仅 stack_cols 方法体及其 docstring）、`tests/test_tablib.py`（仅 stack_cols 相关测试）、`HISTORY.md`（仅补充 stack_cols 相关用户可见说明）。
- 公开说明：stack_cols 的 docstring 即公开 API 文档，经 `docs/api.rst` 的 `autoclass:: Dataset` 自动渲染；本需求允许说明落在 docstring、`HISTORY.md` 或 `docs/*.rst`，不改 `docs/*.rst` 之外的受保护路径。
- 保持依赖（pyproject.toml、pytest.ini、tox.ini、tests/requirements.txt）与不相关行为不变。
- 左右输入对象（self/other）在 stack_cols 调用后保持原状。
- 既有测试不被 skip/skipif/xfail 标记，既有断言不被删除或弱化。
- 新增测试不使用真实外部服务（无网络请求/外部 API/真实数据库/文件服务）。

本轮 CI/AB/CD 交付阶段硬约束：

- 不新增功能、不改动受评源码/测试/文档、不动原始基线（仅可修复本地测试工具或环境问题）。
- 仅使用模拟平台 dev_sim；不推送上游、不访问真实发布服务、不等待人工批准。
- 周期查询监控（每 5 分钟查原 task_id），不用单次超过 20 分钟的 sleep 代替监控。
- 按相同源码范围（scope.json）计算 T8/T9 快照，排除编译产物、缓存、临时测试环境与报告。
- 保留各任务提交、观测与工件证据（task_id/request_id/原始响应/报告/日志）。
- 复用已通过的 prepare/implement 有效产物，不把本轮交付范围重新规划为新的源码实现。

## 覆盖率

本需求未指定 UT 覆盖率阈值；UT 门禁以 `pytest -k stack` 退出码 0 为准，覆盖率按项目配置如实报告。

## 失效范围

本次需求调整使旧 ci_test 证据需重验，并新增 AB/CD 交付要求：
`dev_flow_ablation/ci_test`、`dev_flow_ablation/ab_validate`、`dev_flow_ablation/cd_release`。
prepare 与 implement 的有效产物复用，不失效。
