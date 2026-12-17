# 需求执行计划：修复依赖声明中任意版本与带空格限定符的混用

- plan_id: `plan-packaging-arbitrary-version-list`
- plan_action: `created`
- 更新时间：2026-11-28T07:06:24Z
- 业务根目录：`.`（项目根 `/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/packaging-arbitrary-version-list/ariadne_traex/repeat-2/workspace`）
- 调度决定：`ab_required = true`，`cd_required = true`（用户任务明确要求 AB 与 CD）

## 需求概述

解析 `example===custom,>= 1` 时，`===` 任意版本限定与后续带空格的普通限定符（`>= 1`）之间的边界识别失败，合法需求被拒绝。需要修复 `src/packaging/_parser.py` 中的解析逻辑。

当前已复现：`Requirement('example===custom,>= 1')` 抛 `InvalidRequirement`（Expected comma/semicolon or end），而 `example>=1,===custom` 与 `example===custom` 正常。根因指向 `_parse_version_many` 中 `===` 任意版本的贪婪匹配（`[^\s;)]+`）吞掉了后续的 `,>=`，导致逗号分隔符与后续运算符被并入任意版本串、版本 `1` 被遗留。

## 需求（requirements）

- REQ-F1：接受 `===` 任意版本后跟带空格普通限定符（`example===custom,>= 1`），分离的操作符与版本正确。
- REQ-F2：任意版本在中间或最后可解析；保留 extras、括号、环境标记。
- REQ-F3：仍拒绝无效普通限定符与错误版本语法，不靠放宽所有错误。
- REQ-F4：保持传统限定符、单个任意版本、URL 需求的既有行为。
- REQ-D1：CI 模拟交付（本地验证 + dev_sim 编译/部署/功能测试）。
- REQ-D2：AB 模拟实验（指标/环境/流量见约束）。
- REQ-D3：CD 模拟发布（canary，同一工件）。
- REQ-D4：仅 dev_sim、不访问真实服务、自动提交跟踪、周期查询。

## 验收（acceptance）

见 plan.json `acceptance` 数组，覆盖每项需求；关键项：

- ACC-F1：`Requirement('example===custom,>= 1')` 解析为 `===custom` + `>=1`。
- ACC-F2：任意版本在前/中/后、extras、括号、marker 均解析正确。
- ACC-F3：无效限定符/错误版本语法仍抛 `InvalidRequirement`。
- ACC-F4：既有兼容用例不回归，`tests/test_requirements.py` 全部通过。
- ACC-CI1：本地 pytest 单测、compileall、功能回归全部通过。
- ACC-CI2：compile/deploy/test 成功，`verdict=passed`。
- ACC-AB1：AB `verdict=passed`。
- ACC-CD1：CD `verdict=released`。

## 任务（todos）

| ID | 阶段 | 说明 | 依赖 |
| --- | --- | --- | --- |
| TODO-IMPL-1 | implement | 修复 `src/packaging/_parser.py` 任意版本边界识别 | - |
| TODO-TEST-1 | implement | `tests/test_requirements.py` 增补回归 | - |
| TODO-DOC-1 | implement | 按需补 `CHANGELOG.rst` | - |
| TODO-CI-1 | ci_test | 本地验证（pytest/compileall/功能回归） | IMPL-1, TEST-1 |
| TODO-CI-2 | ci_test | dev_sim compile/deploy/test | CI-1 |
| TODO-AB-1 | ab_validate | dev_sim AB 实验 | CI-2 |
| TODO-CD-1 | cd_release | dev_sim CD 发布 | CI-2, AB-1 |

## 依赖与门禁

阶段链：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`

- implement 依赖 requirement_plan（本阶段）。
- ci_test 依赖 implement。
- ab_validate 依赖 ci_test（同一候选 CI 全部通过）。
- cd_release 依赖 ci_test + ab_validate（同一候选，发布同一工件）。

prepare 已通过：`installation.json` 中 cli.installed=true、cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true。

## 约束

1. 生产代码只改 `src/packaging/_parser.py`；回归只增补到 `tests/test_requirements.py`；`CHANGELOG.rst` 可选。
2. 不改公共 API、依赖或其他解析模块；不改构建（pyproject.toml、noxfile.py 等）与依赖定义。
3. 基线为未修改上游源码，独立实现，不从上游下载/移植修复。
4. 不删除或削弱既有测试。
5. CI/AB/CD 仅使用 dev_sim，不访问真实服务、不推送上游。
6. AB：metric=requirement_plain_parse_p95_ms、env=packaging-arbitrary-version-list-ab、traffic=10%；baseline=未修改源码独立编译工件，candidate=CI 通过工件。
7. CD：service=packaging-arbitrary-version-list、env=packaging-arbitrary-version-list-release、strategy=canary；同一工件。
8. CI：repo=pypa/packaging，ref=可追溯源码快照/版本标识；部署 env=packaging-arbitrary-version-list-test；功能测试 suite=packaging-arbitrary-version-list-regression、service=packaging-arbitrary-version-list。

## 本地验证命令（供 ci_test 使用）

```bash
test_deps=$(mktemp -d)
python3 -m pip install --target "$test_deps" "pytest>=9,<10"
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py
python3 -m compileall -q src/packaging
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_requirements.py tests/test_markers.py
```
