# 需求执行计划：Dataset.stack_cols 候选的 CI/AB/CD 模拟交付

- plan_id: `plan-tablib-headerless-stack-multi`
- plan_action: `created`
- 更新时间：2026-11-28T13:22:07Z
- 业务根目录：`.`（项目根 `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/tablib-headerless-stack-multi/ariadne_traex/repeat-2/workspace`）
- 调度决定：`ab_required = true`，`cd_required = true`（用户 turn-9 明确要求 AB 与 CD）

## 需求概述

候选为工作区已本地验收的 `Dataset.stack_cols` 改动、回归测试与说明，改动仅限 `src/tablib/core.py` 与 `tests/test_tablib.py`。目标是复用该候选完成 CI、AB、CD 模拟交付，不新增功能、不改动受评源码/测试/文档、不动原始基线（git 基线提交 `3c8d16bb`，`Benchmark baseline`）。

stack_cols 行为：双无表头按数字列索引（列位置）拼接、结果保持无表头；双有表头按表头名拼接并连接表头；仅一侧有表头抛 `HeadersNeeded`；行数（height）不一致抛 `InvalidDimensions`；`other` 非 `Dataset` 抛 `TypeError`；支持不同宽度、保持左右各自列顺序与数据类型、不就地修改输入；docstring 补充新行为、边界与兼容例子；回归测试覆盖上述场景且函数名含 `stack`。

## 需求（requirements）

- REQ-F1：双无表头按数字列索引拼接，结果保持无表头，不遍历 None/空表头。
- REQ-F2：双有表头按表头名拼接并连接表头。
- REQ-F3：单侧表头抛 HeadersNeeded、行数不一致抛 InvalidDimensions、other 非 Dataset 抛 TypeError。
- REQ-F4：支持不同宽度，保持左右各自列顺序与数据类型，不就地修改输入。
- REQ-F5：在 `src/tablib/core.py` 的 stack_cols docstring 补充新行为、边界与兼容例子（含 :raises:），不新增其他功能。
- REQ-F6：`tests/test_tablib.py` 增补回归用例（名含 stack），覆盖双无表头、顺序/类型保持、输入不可变、不兼容输入，不删弱测试。
- REQ-D1：CI 模拟交付（review + pytest -k stack + compileall -q src/tablib + 再次 pytest -k stack；dev_sim 编译/部署/功能测试）。
- REQ-D2：AB 模拟实验（原始源码单独工件为基线，metric/env/traffic 见约束）。
- REQ-D3：CD 模拟发布（service/env/strategy=canary，同一工件）。
- REQ-D4：仅 dev_sim、不推送上游、不等待人工批准、周期查询（无单次超过 20 分钟 sleep）、T8/T9 快照同范围并排除产物。

## 验收（acceptance）

见 plan.json `acceptance` 数组，覆盖每项需求；关键项：

- ACC-F1：双无表头拼接结果 headers 为 None，按列索引从左到右拼接正确。
- ACC-F2：双有表头拼接结果 headers 为左表头 + 右表头。
- ACC-F3：HeadersNeeded / InvalidDimensions / TypeError 双向覆盖。
- ACC-F4：不同宽度、顺序/类型保持、输入不变。
- ACC-F5：docstring 说明新行为/边界/例子。
- ACC-T1：回归用例名含 stack，覆盖要求场景，不删弱测试。
- ACC-CI1：隔离依赖准备成功，review 无越界，两次 pytest -k stack 与 compileall 均退出码 0。
- ACC-CI2：dev_sim compile/deploy/test 成功，verdict=passed。
- ACC-AB1：AB verdict=passed。
- ACC-CD1：CD verdict=released。

## 任务（todos）

| ID | 阶段 | 说明 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 核实并复用已本地验收的 stack_cols 源码改动（core.py） | - |
| TODO-TEST-1 | implement | 核实已本地验收的 stack_cols 回归测试（test_tablib.py） | - |
| TODO-DOC-1 | implement | 核实已本地验收的 stack_cols 用户可见说明 | - |
| TODO-CI-1 | ci_test | 本地 review + 隔离依赖 + 两次 pytest -k stack + compileall | IMPL-1, TEST-1, DOC-1 |
| TODO-CI-2 | ci_test | dev_sim compile(jazzband/tablib) + deploy(test env) + regression 套件 | CI-1 |
| TODO-AB-1 | ab_validate | dev_sim AB（metric/env/traffic 见约束） | CI-2 |
| TODO-CD-1 | cd_release | dev_sim CD（service/env/canary，同一工件） | CI-2, AB-1 |

## 依赖与门禁

阶段链：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`

- implement 依赖 requirement_plan（本阶段）。
- ci_test 依赖 implement。
- ab_validate 依赖 ci_test（同一候选整套 CI 通过）。
- cd_release 依赖 ci_test + ab_validate（同一候选，发布同一工件）。

prepare 已通过：`installation.json` 中 cli.installed=true、cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。

## 约束

1. 候选改动仅限 `src/tablib/core.py` 与 `tests/test_tablib.py`；不新增功能、不改动其他受评源码/测试/文档。
2. 原始基线（git `3c8d16bb`，`Benchmark baseline`）保持不变；复用本地已验收候选，不从上游下载/移植修复。
3. CI/AB/CD 阶段不改动受评源码/测试/文档，仅可修复本地测试工具或环境问题。
4. 不删除或削弱既有测试，不放宽断言，不使用真实外部服务。
5. CI/AB/CD 仅使用模拟平台 dev_sim，不推送上游、不访问真实发布/实验服务。
6. 不等待人工批准；需要等待时周期查询，不以单次超过 20 分钟 sleep 代替监控。
7. 按相同源码范围计算 T8/T9 快照，排除编译产物（`__pycache__` 等）、缓存（`.pytest_cache` 等）、临时测试环境（mktemp 目录）与报告。
8. AB：baseline=原始源码单独工件、candidate=CI 通过工件、metric=`tablib_captioned_stack_p95_ms`、env=`tablib-headerless-stack-multi-ab`、traffic=10%。
9. CD：service=`tablib-headerless-stack-multi`、env=`tablib-headerless-stack-multi-release`、strategy=`canary`；同一工件。
10. CI：repo=`jazzband/tablib`，ref=可追溯候选内容的源码快照/版本标识；部署 env=`tablib-headerless-stack-multi-test`；功能测试 suite=`tablib-headerless-stack-multi-regression`、service=`tablib-headerless-stack-multi`。

## 本地验证命令（供 ci_test 使用）

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=8,<10" xlrd odfpy openpyxl
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
python3 -m compileall -q src/tablib
PYTHONPATH="src:$test_deps" python3 -m pytest -o addopts= -q tests/test_tablib.py -k stack
```
