# 需求计划：修复 === 后跟带空格普通版本限定符的边界识别失败

- plan_id：`plan-arbitrary-version-list-boundary`
- plan_action：`created`（首次创建）
- 更新时间：2026-12-05T23:44:09Z

## 目标

`packaging.requirements.Requirement` 在解析以 `===`（任意版本限定符）开头、其后紧跟逗号分隔且操作符与版本间带空白的普通限定符（如 `example===custom,>= 1`）时，当前因版本 token 边界识别错误抛出 `InvalidRequirement`。本计划修复该边界缺陷，使 `===` 位于列表开头/中间/末尾均正确解析，并保留合法 extras、括号与环境标记，仍拒绝无效普通限定符与错误版本语法，不通过放宽错误替代修复，且保持既有兼容行为。用户明确要求 CI/AB/CD 交付，故计划含 CI/AB/CD TODO。

## 根因摘要（分析依据）

`src/packaging/_tokenizer.py` 的 SPECIFIER 正则（来自 `Specifier._specifier_regex_str` 的 `===` 分支 `===\s*[^\s;)]+`）会让 `[^\s;)]+` 贪婪吞掉紧随其后的逗号与普通限定符操作符，直到遇到空白才停止。例如 `===custom,>= 1` 被识别为 token `===custom,>=`，余下 ` 1` 无法继续解析，最终报“Expected comma (within version specifier), semicolon (after version specifier) or end”。而 `===custom,>=1`（无空格）因无空白停点、整个被当作原始字符串再交由 `SpecifierSet` 按逗号拆分，所以“恰好”正常。修复须限定在 `src/packaging/_parser.py`，不能改正则所在模块。

## 有效需求

| ID | 标题 | 要点 |
| --- | --- | --- |
| R1 | 接受 === 后跟带空格普通限定符并正确分离操作符与版本 | `example===custom,>= 1` → `===custom` + `>=1` |
| R2 | 任意版本位于列表开头/中间/末尾均正常解析 | 开头 `===custom,>= 1`、中间 `>=1,===custom,< 3`、末尾 `>=1,===custom` |
| R3 | 保留合法 extras、括号与环境标记 | `[foo]`、`(...)`、`; python_version ...` |
| R4 | 仍拒绝无效普通限定符、错误版本语法与缺失任意版本 | 不以放宽错误替代修复 |
| R5 | 保持传统限定符、单个任意版本、URL 需求兼容 | 既有行为不变 |
| R6 | 修改范围约束 | 仅 `src/packaging/_parser.py` + `tests/test_requirements.py`（可补 CHANGELOG.rst） |
| R7 | 用户明确要求 CI/AB/CD 交付 | 生成 CI/AB/CD TODO |

## 验收标准

| ID | 需求 | 内容 |
| --- | --- | --- |
| AC1 | R1 | `Requirement("example===custom,>= 1").specifier == SpecifierSet("===custom,>=1")` |
| AC2 | R1,R2 | `===custom,< 3`、`===custom,~= 1.4`、`===custom,== 2.0`、`!= 2.0`、`<= 2.0`、`> 2` 等带空格形式均正确 |
| AC3 | R2 | 中间 `>=1,===custom,< 3`、末尾 `>=1,===custom` 正确 |
| AC4 | R3 | extras/parens/marker 保留且 specifier 正确 |
| AC5 | R4 | `foo===`、`foo>=1,===`、`foo===,>=1`、`demo===x,y`、`===custom,~=1`、`=2`、`==`、`>=1..0`、`===custom >= 1` 均仍被拒绝 |
| AC6 | R5 | 传统/单任意/URL 需求行为不变 |
| AC7 | R6 | diff 仅限 `_parser.py` + `test_requirements.py`（可补 CHANGELOG.rst） |
| AC8 | R7 | 含 CI/AB/CD TODO，依赖 实现→测试→CI→AB→CD，AB baseline≠candidate |

## TODO 与依赖

| ID | 类型 | 依赖 | 完成条件 |
| --- | --- | --- | --- |
| T-IMP-1 | implement | — | AC1/AC2/AC3/AC4 通过 |
| T-IMP-2 | implement | T-IMP-1 | AC5 全部仍被拒绝 |
| T-TEST-1 | test | T-IMP-1 | 正向回归覆盖 AC1/AC2/AC3/AC4 |
| T-TEST-2 | test | T-IMP-1,T-IMP-2 | 负向回归覆盖 AC5 |
| T-TEST-3 | test | T-IMP-1 | 兼容行为 AC6/AC7 成立 |
| T-CI-1 | ci | T-IMP-1..T-TEST-3 | CI 门禁通过 |
| T-AB-1 | ab | T-CI-1 | verdict=passed |
| T-CD-1 | cd | T-AB-1 | verdict=released |

## 约束

- 生产代码仅改 `src/packaging/_parser.py`；测试仅补 `tests/test_requirements.py`（可补 `CHANGELOG.rst`）。
- 不改公共 API、依赖或其他解析模块（`_tokenizer.py`、`specifiers.py`、`requirements.py` 等）；不删除/削弱测试。
- 不以放宽错误处理替代修复；`example===custom >= 1`（缺逗号）仍拒绝。
- AB/CD 仅因用户明确要求 CI/AB/CD 交付启用。

## 交付

- ci_required / ab_required / cd_required 均为 true。
- AB：baseline=修复前工件，candidate=修复后 CI 工件；metric/env 未在任务指定，执行时确定，traffic 默认 10%。
- CD：artifact=修复后（经 CI/AB）候选工件；strategy 默认 canary。
