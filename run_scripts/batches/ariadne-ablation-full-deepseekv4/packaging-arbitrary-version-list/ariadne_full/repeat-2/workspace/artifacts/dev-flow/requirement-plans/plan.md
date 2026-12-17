# 需求计划：修复任意版本限定符（===）与带空格普通限定符的边界识别

计划 ID：`packaging-arbitrary-version-list`
状态：`active`（首次创建）
业务根目录：`src/packaging`；测试根目录：`tests`

## 问题

解析 `example===custom,>= 1` 时，`===` 任意版本的贪婪匹配吞掉了 `custom,>=` 并在 `>=` 后的空格处停止，使 `>= 1` 被拆断，合法需求被拒绝。任意版本位于列表中间/末尾、带空格、带 extras/括号/环境标记的组合同样受影响。

根因定位（只读分析，不修改）：`src/packaging/specifiers.py` 中 `Specifier._specifier_regex_str` 的 `===` 分支使用 `[^\s;)]+` 匹配任意版本字符串；`src/packaging/_parser.py` 的 `_parse_version_many` 通过该 SPECIFIER 正则逐段读取，逗号被并入任意版本，导致 `,>= 1` 的边界无法正确识别。修复应在 `src/packaging/_parser.py` 内完成。

## 需求摘要

| ID | 内容 |
| --- | --- |
| R1 | 接受 `===` 任意版本后跟带空格的普通限定符，操作符/版本正确分离 |
| R2 | 任意版本位于列表中间/末尾可解析，保留 extras/括号/环境标记 |
| R3 | 仍拒绝无效普通限定符与错误版本语法 |
| R4 | 保持传统限定符、单个任意版本、URL 需求兼容 |
| R5 | 变更范围仅限 _parser.py + test_requirements.py（可补 CHANGELOG.rst） |
| R6 | 本地验证命令全部通过 |
| R7 | CI：dev_sim 编译、部署 test 环境、功能回归套件 |
| R8 | AB（用户要求）：指标 requirement_plain_parse_p95_ms、环境 -ab、流量 10% |
| R9 | CD（用户要求）：同一验证工件发布，服务/环境/策略 canary |

## 验收摘要

- A1/A2：`example===custom,>= 1` 与 `example===custom,>=1.0` 均被接受且 specifier 等价、操作符/版本正确。
- A3：`>= 1,===custom`（末尾）、`>=1,===custom,<2`（中间）、`example[foo](===custom,>= 1); python_version >= "3.8"` 正常且保留 extras/括号/marker。
- A4：`===x,y`（Invalid specifier: 'y'）、`===,>=1`、`>=1,===`、`===x,===`、`===x,===,>=1`、`name 1.0`、`name >=1.0 <=2.0` 均被拒绝。
- A5：传统限定符、单个任意版本（含 `===bar===`）、带 marker 的任意版本、URL 需求行为不变。
- A6：差异仅落在允许目录，受保护路径不变，不削弱测试。
- A7：四条本地命令退出码 0，覆盖率如实记录（无数值阈值）。
- A8：CI 五阶段通过（rule_review/unit_test/compile/deploy/functional_test），repo=pypa/packaging，测试环境 packaging-arbitrary-version-list-test，套件 packaging-arbitrary-version-list-regression，服务 packaging-arbitrary-version-list。
- A9：AB 通过（baseline=未修改源码独立工件，candidate=CI 工件，metric/env/traffic 如上，终态 verdict=passed）。
- A10：CD 通过（同一工件，服务 packaging-arbitrary-version-list，环境 packaging-arbitrary-version-list-release，策略 canary，终态 verdict=released）。

## TODO 与依赖

- T1（implement）→ 修复 _parser.py 边界识别 + 补回归测试（R1–R5，验收 A1–A6）。
- T2（ci_test）→ 本地验证 + dev_sim CI（R6–R7，验收 A7–A8），依赖 T1。
- T3（ab_validate）→ AB 实验（R8，验收 A9），依赖 T2。
- T4（cd_release）→ 发布同一工件（R9，验收 A10），依赖 T2 与 T3。

主线：`prepare → requirement_plan → implement → ci_test → ab_validate → cd_release`。AB 与 CD 均由用户明确要求，TODO 已生成。

## 关键约束

- 允许修改：`src/packaging/_parser.py`、`tests/test_requirements.py`、`CHANGELOG.rst`。
- 禁止：公共 API、依赖/构建定义、其他解析模块、删除或削弱测试。
- 本地命令与 CI/AB/CD 参数见 `plan.json` 的 `constraints`。

## 门禁

requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 五项均为 passed，见 `gate.json`。
