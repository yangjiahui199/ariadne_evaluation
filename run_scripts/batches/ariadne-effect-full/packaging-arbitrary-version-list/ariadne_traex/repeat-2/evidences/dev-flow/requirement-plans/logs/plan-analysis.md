# requirement_plan 分析记录

- 时间：2026-11-28T07:06:24Z
- 节点：dev_flow/requirement_plan
- plan_action：created（本工作区无既有 requirement-plans 产物，首次创建）

## 输入与前置

- 读取用户 task（见 input.json），并读取 `.ariadne/nodes/dev_flow/requirement_plan/prompts/main.md`、`input.schema.json`、`output.schema.json`。
- 前置核对 `artifacts/dev-flow/prepare/installation.json`：cli.installed=true、cli.snapshot_supported=true，codex/claude-code/traex 三处 skill installed=true → 安装前置通过，无需 prepare_required。
- 基线核对：`git rev-parse HEAD` = `8514b791807e75e9776d9377b64523c691c69414`（`Benchmark baseline`）；`git status --porcelain -- src tests CHANGELOG.rst pyproject.toml noxfile.py` 为空 → 源码/测试/构建为未修改基线。

## 缺陷定位（只读分析，不实现）

- 复现：`Requirement('example===custom,>= 1')` 抛 `InvalidRequirement: Expected comma (within version specifier), semicolon (after version specifier) or end`。
- 对照正常：`demo===opaque,>=1.0`、`demo>=1,===arbitrarystring`、`demo===arbitrarystring,>=1` 解析成功；`demo===x,y` 正确报 `Invalid specifier: 'y'`。
- 根因：`src/packaging/_tokenizer.py` 中 SPECIFIER 使用 `Specifier._specifier_regex_str`（`specifiers.py`），其 `===` 分支 `[^\s;)]+` 贪婪匹配任意版本串，把逗号分隔符与后续运算符一并吞入（`===custom,>=`），版本 `1` 被遗留，导致 `_parse_version_many` 后 `_parse_requirement_details` 在 `1` 处报“Expected comma/semicolon or end”。
- 修复方向（仅改 `src/packaging/_parser.py`）：在 `_parse_version_many` 中让 `===` 任意版本在逗号分隔符处终止，逗号继续作为版本集合分隔符，后续 `>= 1` 按普通限定符解析；同时保留对 `===` 后缺任意版本值、无效普通限定符、错误版本语法的拒绝逻辑。

## 门禁自检（五项）

- requirements_complete：passed（REQ-F1..F4 + REQ-D1..D4 覆盖功能与交付，来源均为用户 task）。
- acceptance_traceable：passed（每项 acceptance 映射 requirement；全部需求有验收）。
- todos_traceable：passed（每个 TODO 映射 requirement/acceptance，含阶段与依赖链）。
- dependencies_valid：passed（阶段链与依赖成立，prepare 已通过）。
- policy_preserved：passed（修改范围、独立实现、不删测试、仅 dev_sim、AB/CD 用户明确要求等约束固化）。

## 结论

- 首次创建计划成功，gate 五项全部 passed；plan_action=created，invalidated_nodes=[]。
- 本节点不执行代码实现、CI/AB/CD，仅产出并维护需求、验收与实现 TODO。
