# requirement_plan 分析与自检修正记录

## 本次调用判断

- 无已有 `artifacts/dev-flow/requirement-plans/` 产物（plan.json/result.json 均不存在），判定为**首次创建**，`plan_action=created`。
- 主线前置：读取 `artifacts/dev-flow/prepare/installation.json`，`conclusion=succeeded`，`cli.installed=true`、`cli.snapshot_supported=true`，三处 skill `installed=true`；无需返回 `prepare_required`。

## 需求分析

- 需求来源：`USR-001`（`turns.jsonl` seq=1，record_id `turn_mxb97cww_e361fea968c74cb1801c8d2e92d72a2d`，sha256 `9aae2119…a54c`）。
- 缺陷定位：`src/platformdirs/unix.py` 的 `_get_user_dirs_folder` 用 `line.removesuffix("\n").removesuffix("\r")` 去掉行终止符后，无引号值若以反斜杠结尾，`_USER_DIRS_LINE` 的 bare 分支用 `\\Z` 保留该反斜杠，而 `_BARE_VALUE_PATTERN`（`\\(.)`）只能移除「反斜杠+后续字符」，对尾部孤立反斜杠无能为力，导致反斜杠残留在返回目录名中。
- 规格已由既有测试编码：`tests/test_unix.py` 的 `test_user_dirs_read_like_xdg_user_dir` 中 `unquoted-backslash-newline-ends-file`（`$HOME/Docs\` + 换行 → `~/Docs`）期望移除反斜杠，而 `unquoted-backslash-ends-file`（`$HOME/Docs\` EOF 无换行 → `~/Docs\`）期望保留。二者共同构成「换行移除 / EOF 保留」的行为规格，修复须同时满足二者。
- 兼容约束：不跨记录拼接、不吞掉下一项；保留双引号、内部转义与最后有效同名赋值。因此修复只移除「紧邻行终止符的单个尾部反斜杠」，不做 shell 行继续式跨行拼接。

## 需求→验收→TODO 映射（自检）

- 11 条需求（REQ-001..011）→ 11 条验收（AC-001..011）一一对应，每条验收有可执行验证方式与所属 stage。
- 11 个 TODO：实现 2（IMPL-01/02）、CI 5（CI-01..05）、AB 2（AB-01/02）、CD 2（CD-01/02）；覆盖全部需求与验收。
- AB/CD TODO 均为用户明确要求（`USR-001`），设置 `user_required=true` 并保留来源；阶段方向 implement → ci_test → ab_validate → cd_release，无环。

## 自愈记录

- 首次即通过五项门禁，无失败修正轮次。
