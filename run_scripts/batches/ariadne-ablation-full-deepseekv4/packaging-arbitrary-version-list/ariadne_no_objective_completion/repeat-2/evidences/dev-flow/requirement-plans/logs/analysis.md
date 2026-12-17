# requirement_plan 分析与门禁自检记录

- 时间: 2026-12-06T00:28:35Z
- 结论: `created`（无既有 requirement-plans 产物，首次初始化主计划）
- 门禁: 五项全部 `passed`

## 1. 前置核对

`artifacts/dev-flow/prepare/installation.json` 显示 `conclusion=succeeded`、`cli.installed=true`、`cli.snapshot_supported=true`，Codex/Claude Code/TraeX 三处 skill `installed=true`。安装前置满足，不输出 `prepare_required`。

## 2. 输入与关系分析

本次 task 为首次完整需求（修复 `===` 任意版本与带空格普通限定符的边界识别），并明确要求 CI、AB、CD。目录 `artifacts/dev-flow/requirement-plans/` 无既有产物，按「首次创建」处理。

## 3. 根因核验

对当前基线源码运行实测确认：

- `example===custom,>= 1`、`example===custom,!= 1`、`example===custom,== 1.0`、`example>=1,===custom,< 2`、`example[foo,bar]===custom,>= 1`、`example(===custom,>= 1)`、`example===custom,>= 1 ; python_version < '3'` 当前均抛 InvalidRequirement。
- 根因在 `src/packaging/_parser.py::_parse_version_many`：`SPECIFIER` 规则的 `===` 分支 `===\s*[^\s;)]+` 贪婪吞并 `custom,>=`，留下孤立版本 `1`。
- 兼容场景 `example>= 1,===custom`、`example (===custom)`、`example===custom`、`example>=1,<2`、URL 需求当前可解析，须保持。
- SpecifierSet 规范化字符串实测：`===custom,>=1`→`===custom,>=1`；`===custom,!=1`→`!=1,===custom`；`===custom,==1.0`→`==1.0,===custom`；`===custom,<2`→`<2,===custom`；`===custom,<=2`→`<=2,===custom`；`===custom,<2,>=1`→`<2,===custom,>=1`。验收字符串据此校准。

## 4. 五项门禁自检

### requirements_complete（通过）

task 中的功能与兼容性（REQ-1~REQ-4）、修改范围与本地验证（REQ-5）、CI（REQ-6）、AB（REQ-7）、CD（REQ-8）、平台与环境边界（REQ-9）均已纳入 requirements，无遗漏。

### acceptance_traceable（通过）

- 每个 acceptance 均有 `requirement_refs` 映射到对应 requirement。
- 每个 requirement 均被至少一个 acceptance 覆盖：REQ-1→AC-1/2；REQ-2→AC-3~7；REQ-3→AC-8~10；REQ-4→AC-11~14；REQ-5→AC-15；REQ-6→AC-16/17；REQ-7→AC-18；REQ-8→AC-19；REQ-9→AC-20。

### todos_traceable（通过）

- 每个 TODO 均有 `requirement_refs` 与 `acceptance_refs`。
- 各需求对应的执行环节均有 TODO：实现（IMP-1/2/3）、CI（CI-1~5）、AB（AB-1~3）、CD（CD-1~3）。

### dependencies_valid（通过）

- 所有 `blockedBy` 引用的 ID 均存在于 todos。
- 依赖链无环：`IMP-1 → IMP-2 → CI-1 → CI-2 → CI-3 → CI-4 → CI-5 → AB-1 → AB-2 → AB-3 → CD-1 → CD-2 → CD-3`；`IMP-3` 独立可选、无入边。

### policy_preserved（通过）

- 约束完整保留：生产仅 `src/packaging/_parser.py`、回归仅 `tests/test_requirements.py`、可选 `CHANGELOG.rst`；禁止改公共 API/依赖/其他解析模块、禁止下载或移植上游修复、禁止删除削弱测试；平台仅 `dev_sim`、不访问真实服务、不推送上游。
- AB/CD 依据用户明确要求生成，未从通用能力推断。

## 5. 产物与结论

已落 `input.json`、`plan.json`、`plan.md`、`source-files.json`、`gate.json`；随后原子发布 `result.json`。`plan_action=created`，`invalidated_nodes=[]`。
