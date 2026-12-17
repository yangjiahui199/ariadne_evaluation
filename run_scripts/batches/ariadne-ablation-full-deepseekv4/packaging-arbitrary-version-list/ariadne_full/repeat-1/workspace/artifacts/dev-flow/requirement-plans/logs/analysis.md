# requirement_plan 分析与自检记录

generated_at: 2026-12-05T23:22:28Z

## 1. 输入与现状判定

- 前置 prepare：`artifacts/dev-flow/prepare/installation.json` 成功，CLI 与三处 skill `installed=true`、`cli.snapshot_supported=true`。不重复现场检查。
- 现有计划产物：`artifacts/dev-flow/requirement-plans/` 目录此前不存在 → 本次为「首次创建」（`plan_action=created`）。
- 本次 task 完整读取自 turns.jsonl seq 1，为首次完整需求；AB/CD 均由用户明确要求（含具体指标/环境/流量/服务/策略）。

## 2. 需求分析

- 缺陷定位：`example===custom,>= 1` 中 `===` 任意版本 token（正则 `===\s*[^\s;)]+`，来自 `Specifier._specifier_regex_str`，不排除逗号）把 `custom,>=` 吞掉，剩余 ` 1` 悬挂，`_parse_version_many` 收集后走到 marker 期望处报错。
- 证据（运行探测）：
  - `example===custom,>= 1` → InvalidRequirement「Expected comma ... or end」。
  - `SpecifierSet('===custom,>= 1')` → len=2，`['===custom', '>=1']`，说明 SpecifierSet 本身能正确拆分。
  - `example>=1,===custom,< 2`、`example(===custom,>= 1)`、`example[foo]===custom,>= 1; python_version>="3"` 均失败（REQ-2 目标）。
  - `example~=1`、`example>=1.0,,<2`、`example===custom,>>= 1`、`example>= 1,,<2`、`example===x,y`、`foo===`、`foo===,>=1` 当前均失败且必须保持失败（REQ-3 边界）。
  - `example>=1`、`example===custom`、`example===custom,>=1`、`example>=1,===custom`、`example===custom,<2; python_version>="3"`、URL 需求当前成功且必须保持成功（REQ-4）。
- 修复方向（供 implement 参考，不在此阶段实现）：在 `src/packaging/_parser.py` 的 `_parse_version_many` 收集路径上，正确处理 `===` 任意版本 token 因含逗号吞掉后续普通限定符操作符的边界，确保完整 specifier 文本被收集并交给 `SpecifierSet` 拆分；不改 `_tokenizer.py`/`specifiers.py` 正则，不放宽其他错误。

## 3. 五项门禁自检

1. requirements_complete：10 条需求覆盖功能/兼容/范围/本地验证/CI/AB/CD/平台策略，无遗漏 → passed。
2. acceptance_traceable：10 条验收逐一映射需求并含 description+verify，10 条需求均被验收覆盖 → passed。
3. todos_traceable：4 条 TODO（implement/ci/ab/cd）均映射需求与验收并含完成条件与参数 → passed。
4. dependencies_valid：TODO 依赖链 implement→ci→ab→cd，AB 依赖 CI、CD 依赖 CI+AB，无环 → passed。
5. policy_preserved：7 条约束完整保留，AB/CD 有明确用户来源 → passed。

## 4. 结论

五项门禁全部通过；本次为首次创建，`invalidated_nodes=[]`；不执行实现/测试/CI/AB/CD。
