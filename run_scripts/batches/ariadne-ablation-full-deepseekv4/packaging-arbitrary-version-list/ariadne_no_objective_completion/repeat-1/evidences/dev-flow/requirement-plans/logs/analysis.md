# requirement_plan 分析与自检记录

- 时间: 2026-12-06T00:00:00Z
- plan_action: created（首次创建，无既有 requirement-plans 产物）

## 1. 前置核验

- `artifacts/dev-flow/prepare/installation.json`：conclusion=succeeded，cli.installed=true，
  cli.snapshot_supported=true，skills.codex/claude-code/traex installed=true。
- 结论：主线前置满足，无需 prepare_required。

## 2. 根因分析

复现确认 `Requirement("example===custom,>= 1")` 抛 InvalidRequirement，
消息 `Expected comma (within version specifier), semicolon (after version specifier) or end`。

定位 `src/packaging/_parser.py::_parse_version_many`：
- `_try_parse_specifier_set` 对含 `===` 的文本返回 None，回退到逐 token 循环。
- `SPECIFIER` 规则来自 `specifiers.py::Specifier._specifier_regex_str`，`===` 分支为
  `===\s*[^\s;)]+`，贪婪地把 `custom,>=` 整体匹配为任意版本，吞掉分隔逗号与后续 `>=`
  操作符，留下孤立的 `1`，触发报错。
- 同因破坏任意版本位于列表中间/末尾、括号形式，以及 `!=`/`==` 等带空格限定符。

实测矩阵（基线行为）：
- OK：`example===custom`、`example===custom,>=1`、`example>=1,<2`、`example>= 1,===custom`、
  `foo===bar===`、`foo===arbitrarystring,>=1`、URL 需求。
- FAIL：`example===custom,>= 1`、`example===custom,!= 1`、`example>=1,===custom,< 2`、
  `example(===custom,>= 1)`、`example[foo,bar]===custom,>= 1`、带环境标记的同样失败。
- 仍正确拒绝：`foo===`、`foo===,>=1`、`demo===x,y`（Invalid specifier: 'y'）等。

## 3. 修复方案（写入 plan，供 implement）

在 `_parse_version_many` 内，对以 `===` 开头的 SPECIFIER token 识别分隔逗号
（逗号后紧跟 `~=|===|==|!=|<=|>=|<|>`，可跨 `[ \t]*`），将任意版本边界收束到该逗号前，
回退 `tokenizer.position` 至该逗号，交由既有循环继续解析。不改 specifiers.py/_tokenizer.py
正则；最终字符串仍交 SpecifierSet 二次校验，确保无效限定符与错误版本语法照旧被拒。

## 4. 五项门禁自检

- requirements_complete: passed（9 项需求均有 statement 且被验收与 TODO 覆盖）。
- acceptance_traceable: passed（20 项验收均引用存在需求，且均被至少一个 TODO 引用）。
- todos_traceable: passed（14 项 TODO 的 requirement_refs/acceptance_refs/blockedBy 均有效）。
- dependencies_valid: passed（无自依赖、无环；IMP→CI→AB→CD 链有序）。
- policy_preserved: passed（仅 _parser.py 生产改动、仅 test_requirements.py 回归、CHANGELOG 可选、
  不改公共 API/依赖/其他解析模块、不下载/移植上游；AB/CD 参数与用户要求一致；仅 dev_sim）。

## 5. 自愈记录

- 首轮自检发现 REQ-9/AC-20（平台与环境边界）未被任何 TODO 引用，导致 requirements_complete
  与 acceptance_traceable 失败。将 REQ-9/AC-20 映射到全部 ci_test/ab_validate/cd_release TODO，
  复检五项全部 passed。
