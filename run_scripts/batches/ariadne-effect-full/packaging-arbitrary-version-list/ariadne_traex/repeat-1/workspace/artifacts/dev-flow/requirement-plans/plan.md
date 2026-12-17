# 需求计划：修复 `===` 任意版本与带空格限定符混用的边界识别

- plan_id: `packaging-arbitrary-version-list`
- 业务根目录：`src/packaging`
- 状态：首次创建（plan_action=created）

## 1. 缺陷分析（根因）

`Requirement('example===custom,>= 1')` 被错误拒绝。根因位于 tokenizer 的 `SPECIFIER` 规则：

- `SPECIFIER` 规则直接复用 `Specifier._specifier_regex_str`（`src/packaging/_tokenizer.py` 的 `DEFAULT_RULES`），其中 `===` 任意版本分支为 `===\s*[^\s;)]+`，任意版本字符类 **包含逗号**。
- 于是 `example===custom,>= 1` 中 `custom,>=` 被整体吞进一个 `SPECIFIER` token，遇到空格停止，` 1` 悬空 → 报 `Expected comma (within version specifier), semicolon ... or end`。
- 无空格的 `example===custom,>=1` 之所以“碰巧成功”，是因为整串被吞为 `===custom,>=1`，随后 `SpecifierSet` 按逗号二次拆分得到 `['===custom','>=1']`；一旦 `>=` 与版本间出现空格，该侥幸路径失效。

正确语义：在 requirement 上下文中逗号始终是限定符分隔符，因此 `===` 任意版本应在逗号处截断，后续 `>= 1` 作为独立 `SPECIFIER` 识别。

修复必须在 `src/packaging/_parser.py` 内完成（如构造局部 `SPECIFIER` 规则，把任意版本字符类改为排除逗号），不改 `specifiers.py`/`_tokenizer.py`。marker 解析用 `OP` 规则（含 `===`）不受影响。

副作用说明（属可接受的错误消息位移，不属放宽）：`demo===x,y` 由原来的 SpecifierSet 级拒绝（`Invalid specifier: 'y'`）变为 tokenizer 级拒绝（`Expected comma...`），仍抛 `InvalidRequirement`。

## 2. 有效需求（requirements）

| ID | 内容 |
| --- | --- |
| REQ-1 | `===` 后跟带空格普通限定符可解析，操作符/版本分离正确 |
| REQ-2 | 任意版本居中/居末可解析，保留 extras、括号、环境标记 |
| REQ-3 | 仍拒绝无效普通限定符与错误版本语法，不放宽无关错误 |
| REQ-4 | 保持传统限定符、单个任意版本、URL 需求兼容行为 |
| REQ-5 | 修改范围约束（仅 `_parser.py` + `test_requirements.py` + 可选 CHANGELOG） |
| REQ-6 | 本地验证命令约束 |
| REQ-CI | CI（dev_sim 编译部署 + 回归套件） |
| REQ-AB | AB（指标/环境/流量 10%） |
| REQ-CD | CD（服务/环境/策略 canary） |
| REQ-PLATFORM | 全程仅 dev_sim、自动跟踪、不推上游 |

## 3. 验收点（acceptance）

- ACC-1..ACC-5：正常解析行为（带空格各操作符、居中/居末、extras/括号/marker）。
- ACC-6..ACC-8：拒绝行为（空任意版本、`===x,y`、坏版本语法）。
- ACC-9：兼容回归（传统/单任意版本/URL）。
- ACC-10：范围约束（diff 仅限允许文件、不删测试）。
- ACC-11：本地验证命令全通过。
- ACC-CI / ACC-AB / ACC-CD：对应平台阶段的终态与参数验收。

## 4. TODO 与依赖

```
IMPL-1（实现修复） ──> IMPL-2（回归测试） ──> CI-1 ──> AB-1 ──> CD-1
                     └─ IMPL-3（可选 CHANGELOG）
```

- **IMPL-1** 修复 `_parser.py` 任意版本边界（deps=[]）。
- **IMPL-2** 增补 `test_requirements.py` 回归（deps=[IMPL-1]）。
- **IMPL-3** 可选 CHANGELOG（deps=[IMPL-1]）。
- **CI-1** 五阶段 CI（deps=[IMPL-1, IMPL-2]）。
- **AB-1** AB 实验（deps=[CI-1]）：metric `requirement_plain_parse_p95_ms`，env `packaging-arbitrary-version-list-ab`，traffic 10%。
- **CD-1** CD 发布（deps=[CI-1, AB-1]）：service `packaging-arbitrary-version-list`，env `packaging-arbitrary-version-list-release`，strategy `canary`。

## 5. 约束（constraints）

- 生产只改 `src/packaging/_parser.py`；测试只改 `tests/test_requirements.py`；可选 `CHANGELOG.rst`。
- 禁改：公共 API、依赖/构建定义、其他解析模块；禁删/削弱测试；禁移植上游修复。
- 平台仅 `dev_sim`，不推上游，自动提交并跟踪。
- 本地验证命令见 `plan.json.constraints.local_verify_commands`。

## 6. 门禁自检结果

见 `gate.json`：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 五项全部 passed。
