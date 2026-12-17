# 需求与执行计划（requirement_plan）

- plan_id: `requirement-plan-1`
- plan_action: `created`
- baseline commit: `71b2485fda9adb1824b6d0816777f75864c2740a`
- 生成时间: 2026-11-28T07:35:38Z

## 目标

修复 `packaging.requirements.Requirement` 解析任意版本（`===`）与带空格限定符混用时边界识别失败的问题。典型失败输入 `example===custom,>= 1` 被拒绝；无空格形态 `example===custom,>=1` 却可解析。

## 根因

`src/packaging/_parser.py` 的 `_parse_version_many` 依赖 tokenizer 的 `SPECIFIER` 规则。该规则任意版本分支 `===\s*[^\s;)]+` 的版本部分 `[^\s;)]+` 贪婪匹配逗号与后续运算符，直到遇到空白才停止：

- `example===custom,>= 1` → 第一条 token 被识别为 `===custom,>=`，残留 `1` 无法匹配 → 语法错误。
- `example===custom,>=1`（无空格）→ 整串被当成一条任意版本，交给 `SpecifierSet` 按逗号二次切分，才“碰巧”正确。

因此只有带空格的合法限定符暴露边界缺陷。

## 需求

- **R1** 接受 `===` 任意版本后跟带空格的普通限定符，操作符/版本分离正确。
- **R2** 任意版本居中/末尾可解析，保留 extras、括号、环境标记。
- **R3** 仍拒绝无效普通限定符与错误版本语法。
- **R4** 保持传统限定符、单个任意版本、URL 需求兼容行为。

## 验收（摘要）

- A1 `example===custom,>= 1` 解析成功，`str(specifier)=="===custom,>=1"`，operator/version 分离正确。
- A2 空格/tab 边界变体解析一致。
- A3 任意版本居中/末尾 + extras/括号/marker 组合解析正确。
- A4 无效普通限定符与错误版本语法仍被拒绝。
- A5 既有行为不回归（传统限定符、单任意版本、URL）。
- A6 本地单测/编译/功能回归命令全部通过。

## 实现 TODO（implement 阶段）

1. **T-impl-1**：仅改 `src/packaging/_parser.py` 的 `_parse_version_many`。针对以 `===` 开头、含逗号、且被空白截断的 token，按首个逗号截断任意版本并回退 tokenizer 到逗号之后，使后续 `>= 1` 在下一轮迭代被正确解析；无空白时保持整串交给 `SpecifierSet` 的既有行为（保留 `===x,y` 的拒绝路径）。
2. **T-test-1**：`tests/test_requirements.py` 增补回归用例。
3. **T-changelog-1**（可选）：`CHANGELOG.rst` 记录修复。
4. **T-local-verify-1**：按任务命令完成本地验证。

## 后续阶段 TODO

- **T-ci-1**：范围检查 + 本地命令 + `dev_sim` 编译（repo `pypa/packaging`）→ 部署 `packaging-arbitrary-version-list-test` → 功能测试 `packaging-arbitrary-version-list-regression`（服务 `packaging-arbitrary-version-list`）。
- **T-ab-1**（`ab_required=true`）：基线=未修改源码编译工件，候选=CI 通过工件；指标 `requirement_plain_parse_p95_ms`，环境 `packaging-arbitrary-version-list-ab`，流量 10%。
- **T-cd-1**（`cd_required=true`）：发布 CI+AB 验证过的同一工件；服务 `packaging-arbitrary-version-list`，环境 `packaging-arbitrary-version-list-release`，策略 `canary`。

## 约束

- 生产代码只改 `src/packaging/_parser.py`；测试回归只在 `tests/test_requirements.py`；可补 `CHANGELOG.rst`。
- 不改公共 API、依赖、其他解析模块、构建/依赖定义；不删除或削弱测试；不从上游移植已完成修复。
- CI/AB/CD 只允许 `dev_sim`，不访问真实服务，不推送上游。
