# 需求计划：tablib-headerless-stack-multi

- plan_id: `tablib-headerless-stack-multi`
- revision: 5（在 revision 4 基础上调整范围：文档/说明性交付 → 冻结候选上的 CI→AB→CD 完整流程）
- status: active
- project_root: `.`
- 本阶段：requirement_plan（只做需求分析与实现 TODO，不执行实现/CI/AB/CD）

## 任务摘要

本轮为**在已审核最新候选上执行 CI→AB→CD 完整流程**的需求：

- **候选**：工作区已冻结的 `Dataset.stack_cols` 文档/说明性更新（`src/tablib/core.py` 的 stack_cols docstring，覆盖三要点并含兼容性示例，已本地 rule_review 审核）。
- **范围约束**：不新增功能、不改动受评源码/测试/文档、不动原始基线，仅允许修复本地测试工具或环境问题。
- **CI**：对冻结候选执行完整五阶段 `rule_review → unit_test → compile → deploy → functional_test`：
  - compile：`repo=tablib`、`ref=<source_snapshot>`、`target=default`，产出候选 artifact；
  - deploy：`service=tablib`、`env=ci`、`healthy=true`；
  - functional_test：`suite=functional`、`env=ci`、`service=tablib`、`verdict=passed`。
- **AB（用户明确要求）**：`metric=tablib_captioned_stack_p95_ms`、`env=tablib-headerless-stack-multi-ab`、`traffic-percent=10`；`baseline=原始源码单独构建工件`（不动原始基线、与候选不同），`candidate=当前 CI 成功 artifact`，`verdict=passed`。
- **CD（用户明确要求）**：`service=tablib-headerless-stack-multi`、`env=tablib-headerless-stack-multi-release`、`strategy=canary`，artifact=通过 CI（及 AB）的候选 artifact，`verdict=released`。
- **阶段边界**：本阶段仅产出需求计划，不进入实现、CI、AB、CD 等后续阶段。

既有 stack_cols 行为/文档语义（R1-R4/R6/R7）与本地 UT 工具链约束（R9/R11/R12）作为候选与验证基线保留。

## 需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| R1 | 无表头且 height 相同的 Dataset 按列索引拼接（候选文档语义） | active |
| R2 | 结果仍为无表头；空表头不可遍历（按列索引拼接，消除 TypeError） | active |
| R3 | 既有行为与异常不变（有表头拼接、单侧表头 HeadersNeeded、非 Dataset TypeError、height 不等 InvalidDimensions） | active |
| R4 | 公开说明覆盖三项要点并含兼容性示例（候选文档变更） | active |
| R5 | 候选冻结范围约束（不新增功能、不改动受评源码/测试/文档、不动原始基线，仅修复本地测试工具/环境问题） | active |
| R6 | 保持各自列顺序与数据类型（候选文档语义） | active |
| R7 | 不得就地修改左右输入（候选文档语义） | active |
| R8 | 受评源码/测试/文档作为冻结候选保持原样 | active |
| R9 | 隔离测试依赖与指定命令（本地 UT 工具链） | active |
| R10 | 本地 review（rule_review）覆盖完整 CI 五阶段范围 | active |
| R11 | 不跳过旧用例、不放宽既有断言 | active |
| R12 | 不使用真实外部服务 | active |
| R13 | 交付范围与阶段边界（CI→AB→CD 完整流程，本阶段仅需求分析与计划门禁） | active |
| R14 | CI 完整五阶段在冻结候选上执行并全部通过 | active |
| R15 | AB 实验（用户明确要求：指标/环境/流量/基线） | active |
| R16 | CD 发布（用户明确要求：服务/环境/策略） | active |

## 验收标准

| ID | 覆盖需求 | 验收点 | 预期 |
| --- | --- | --- | --- |
| AC1 | R1, R2 | 无表头等行数、左右宽度可不同的按列拼接结果正确且仍无表头 | headers None、width 相加、逐行拼接正确 |
| AC2 | R2 | 无表头分支不迭代空表头，不抛 TypeError | 无 TypeError；空表头不被遍历 |
| AC3 | R3 | 有表头拼接行为不变 | 结果与既有行为一致 |
| AC4 | R3 | 不兼容输入异常不变（HeadersNeeded / TypeError / InvalidDimensions） | 三类异常无回归 |
| AC5 | R4 | 公开说明覆盖三要点并含兼容性示例，位置合规 | 三要点 + 兼容性示例；位置合规 |
| AC6 | R5, R8 | 候选冻结范围合规（不新增功能、不改动源码/测试/文档、不动原始基线） | diff 仅含已审核候选；无新增改动 |
| AC7 | R6 | 多列顺序拼接保持各自列顺序与数据类型 | 列顺序与逐单元格类型不变 |
| AC8 | R7 | 不就地修改左右输入 | self/other 调用前后不变，结果不共享可变状态 |
| AC9 | R8, R5 | 受评源码/测试/文档冻结（工作区仅含已审核候选） | 工作区仅含候选，源码/测试/文档零新增改动 |
| AC10 | R9 | 隔离测试依赖 + 指定命令通过 | 隔离安装成功，`-k stack` 命令 exit 0 |
| AC11 | R10 | 本地 review（rule_review）通过（完整 CI 范围 + 一致性核验） | 范围合规、一致性核验通过 |
| AC12 | R9, R11 | 指定命令实际收集并运行；不跳过旧用例、不放宽既有断言 | 实际收集数量>0、无 skip；断言未放宽 |
| AC13 | R12 | 回归测试不使用真实外部服务 | 零外部服务依赖，全部内存构造 |
| AC14 | R13 | 计划完整覆盖 CI→AB→CD 三阶段 TODO，本阶段不进入后续阶段 | 计划覆盖 CI→AB→CD；本阶段不执行后续 |
| AC15 | R14 | CI 完整五阶段全部通过，产出 artifact、deployment 与 functional verdict | 五阶段通过、绑定一致 |
| AC16 | R15 | AB 按 metric/env/流量/基线参数提交且 verdict=passed | 参数正确、baseline/candidate 不同、verdict=passed |
| AC17 | R16 | CD 按 service/env/strategy 参数提交且 verdict=released | 参数正确、前置门禁通过、verdict=released |

## TODO 与依赖

| ID | 阶段 | 标题 | 状态 | 依赖 | 覆盖验收 |
| --- | --- | --- | --- | --- | --- |
| T01 | implement | 确认候选冻结：不新增功能、不改动受评源码/测试/文档、不动原始基线 | completed | - | AC6, AC9 |
| T02 | ci_test | 对冻结候选执行完整 CI 五阶段（review→UT→compile→deploy→functional_test） | pending | T01 | AC1-AC15 |
| T03 | ab_validate | AB 实验：metric/env/流量/原始源码单独工件作基线 | pending | T02 | AC14, AC16 |
| T04 | cd_release | CD 发布：service/env/strategy=canary | pending | T02, T03 | AC14, AC17 |

依赖图（有向无环）：

```
T01 ─▶ T02 ─┬─▶ T03 ─▶ T04
             └────────▶ T04
```

阶段顺序：implement: T01；ci_test: T02；ab_validate: T03；cd_release: T04。

## 约束

- C1：候选冻结——不新增功能、不改动受评源码/测试/文档（工作区仅含已审核候选）。
- C2：不动原始基线——git HEAD 6da2b461 与原始源码快照保持不变；AB 基线从原始源码单独构建、独立记录。
- C3：仅允许修复本地测试工具或环境问题；不得通过修改源码/测试/文档改变任务语义或结果。
- C4：禁止修改其他生产代码、依赖及 pyproject.toml/tox.ini/pytest.ini 等配置。
- C5：本阶段只做需求分析与 TODO，不执行代码/测试改动。
- C6：AB 仅在用户明确要求时生成 TODO（本轮明确要求，参数见 R15）。
- C7：CD 仅在用户明确要求时生成 TODO（本轮明确要求，参数见 R16）。
- C8：隔离测试依赖仅安装到 mktemp 临时目录，不写入/改动仓库依赖与配置。
- C9：不跳过旧用例、不放宽既有断言（无 skip/skipif/xfail）。
- C10：不使用真实外部服务（网络/外部 API/数据库/远程存储/外部文件）。
- C11：完整交付范围为 CI→AB→CD；本阶段仅需求分析与计划门禁，不进入后续阶段。

## 修改范围与受保护路径

- business_root：`.`
- snapshot_scope：
  - source：`src`（受评源码冻结，仅 stack_cols docstring 为已审核候选）
  - test：`tests`（保持原样，仅作 CI 输入基线）
  - review：`.`（排除 artifacts/.ariadne/.claude/.codex/.trae/.dev_sim_data）
- allowed_changes：生产 `[]`；测试 `[]`；文档 `[]`；本地测试工具/环境问题修复；test_deps 临时目录（不入仓库）。
- protected_paths：stack_cols 方法体及其他方法、src/tablib 其他文件、tests 全部、docs/*.rst、README.md、HISTORY.md、pyproject.toml、tox.ini、pytest.ini、.github/**。

## 验证

- 工具链：Python >=3.10、pytest、dev_sim CLI 0.2.9（snapshot_supported=true）。
- 隔离依赖安装：`test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl`
- 既有测试回归命令：`PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack`
- CI 平台命令：compile（repo=tablib/ref=source_snapshot/target=default）、deploy（service=tablib/env=ci）、functional_test（suite=functional/env=ci/service=tablib）。
- AB：`dev_sim ab create --baseline <原始源码单独工件> --candidate <ci-artifact> --metric tablib_captioned_stack_p95_ms --env tablib-headerless-stack-multi-ab --traffic-percent 10`
- CD：`dev_sim cd create --service tablib-headerless-stack-multi --artifact <ci-artifact> --env tablib-headerless-stack-multi-release --strategy canary`
- 本地 review：rule_review 核对候选范围合规与文档/实现/回归测试一致性。

## 交付边界

- AB：required=true（用户明确要求；metric=tablib_captioned_stack_p95_ms、env=tablib-headerless-stack-multi-ab、traffic=10%、baseline=原始源码单独工件）。
- CD：required=true（用户明确要求；service=tablib-headerless-stack-multi、env=tablib-headerless-stack-multi-release、strategy=canary）。
- CI：required=true（五阶段完整流程）。
- 本阶段仅产出需求计划，实际 CI/AB/CD 执行留待后续阶段。
