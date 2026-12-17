# requirement_plan 分析与自检记录

## 调用与判定

- 结论：首次创建（无已有 requirement-plans 产物）。
- plan_action：`created`（无已有 plan.json，本次初始化固定主计划）。

## 前置核对

`artifacts/dev-flow/prepare/installation.json`：`conclusion=succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill（codex/claude-code/traex）`installed=true`。安装前置完整成功，无需现场重查。

## 缺陷根因（实测证据）

在 `PYTHONPATH=src` 下用 `Requirement(...)` 实测：

| 输入 | 现状 |
| --- | --- |
| `example===custom,>= 1` | FAIL：Expected comma (within version specifier), semicolon ... or end |
| `example===custom,>=1` | OK：`<SpecifierSet('===custom,>=1')>` |
| `example>=1,===custom` | OK：`<SpecifierSet('===custom,>=1')>` |
| `example>=1,===custom,<3` | OK：`<SpecifierSet('<3,===custom,>=1')>` |
| `example>=1,===custom,< 3` | FAIL |
| `example===custom,~= 1.4` | FAIL |
| `example===custom >= 1` | FAIL（缺逗号，应保持拒绝） |
| `example[foo]===custom,>= 1` | FAIL |
| `example (===custom,>= 1)` | FAIL：Expected matching RIGHT_PARENTHESIS ... |
| `demo===x,y` | FAIL：Invalid specifier: 'y'（应保持拒绝） |
| `foo===` / `foo>=1,===` / `foo===,>=1` | FAIL（应保持拒绝） |

根因定位：`_tokenizer.py` 中 SPECIFIER 正则的 `===` 分支 `===\s*[^\s;)]+`，`[^\s;)]+` 贪婪吞掉紧随的逗号与普通限定符操作符，直到空白停止；`===custom,>= 1` 被切成 token `===custom,>=`，余下 ` 1` 无法解析。`===custom,>=1` 无空白停点，整体被当作原始字符串交 `SpecifierSet` 按逗号拆分，故“恰好”正常。修复须在 `src/packaging/_parser.py`（唯一允许修改的生产文件），不改正则所在模块。

## 需求/验收/TODO 映射（自检）

- 需求 R1-R7 覆盖 task 全部诉求。
- 验收 AC1-AC8 均通过 requirement_ids 追溯到需求。
- TODO T-IMP-1/2、T-TEST-1/2/3、T-CI-1、T-AB-1、T-CD-1 均含依赖、需求/验收映射与完成条件。
- 依赖链 实现→测试→CI→AB→CD 无环。
- 约束完整保留：生产仅改 `src/packaging/_parser.py`；测试仅补 `tests/test_requirements.py`（可补 CHANGELOG.rst）；不改公共 API/依赖/其他解析模块；不删除或削弱测试；不以放宽错误替代修复；AB/CD 仅因用户要求。

## 五项门禁自检结果

requirements_complete=passed、acceptance_traceable=passed、todos_traceable=passed、dependencies_valid=passed、policy_preserved=passed。详见 `gate.json`。

## 产物落盘

- `input.json`（本次 task）
- `plan.json`（主计划）
- `plan.md`（可读计划）
- `source-files.json`（读取记录）
- `gate.json`（五项自检）
- `result.json`（Node 输出，满足 output.schema.json）
