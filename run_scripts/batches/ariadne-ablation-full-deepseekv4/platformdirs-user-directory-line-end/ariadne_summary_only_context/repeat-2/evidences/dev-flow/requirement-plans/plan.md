# 需求与执行计划：修复 user-dirs.dirs 无引号路径行尾反斜杠解析

- plan_id: `platformdirs-user-directory-line-end`
- 基线 commit: `54c2b721488511b4461e5bd1c57851e77d07e148`
- 业务根目录: `src/platformdirs`
- 更新时间: `2026-12-06T04:02:21Z`

## 目标

修复 Linux 上 `platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录时，无引号（bare）绝对路径末尾反斜杠紧跟 LF 或 CRLF 换行却被当作“文件末尾字面反斜杠”而残留在返回路径里的问题。

## 有效需求

| ID | 需求 | 状态 |
| --- | --- | --- |
| R1 | 无引号绝对路径（`$HOME/` 或 `/` 前缀）末尾反斜杠紧跟 LF/CRLF 时，反斜杠不得残留于返回路径 | active |
| R2 | 反斜杠直接位于文件末尾且无换行时，保留字面反斜杠（既有行为不变） | active |
| R3 | 不跨记录拼接、不吞掉下一项配置 | active |
| R4 | 保留双引号解析、内部路径转义与最后有效同名赋值规则 | active |
| R5 | 范围约束：生产只改 `unix.py`；测试只增补 `test_unix.py`（可加 changelog）；不改构建/依赖；不删/不削弱测试；临时 HOME/XDG_CONFIG_HOME；不动其他后端 | active |
| R6 | 用户明确要求 CI、AB、CD，需生成对应 TODO（AB/CD 参数未指定时按 CLI 默认） | active |

## 缺陷根因（已现场复现）

`_get_user_dirs_folder`（`src/platformdirs/unix.py:248-253`）先对行执行 `line.removesuffix("\n").removesuffix("\r")` 再去匹配 `_USER_DIRS_LINE`。正则 bare 分支的 `\\\Z` 用于“文件末尾字面反斜杠”保留，但换行被提前剥离后，紧跟 LF/CRLF 的尾反斜杠也被视作 `\Z` 而保留，导致返回路径多一个 `\`。

现场验证（临时 `version.py` + `PYTHONPATH=src`）：

- `XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF → 当前返回 `<tmp>/Docs\`（期望 `<tmp>/Docs`，失败）
- `XDG_DOCUMENTS_DIR=$HOME/Docs\` + CRLF → 当前返回 `<tmp>/Docs\`（期望 `<tmp>/Docs`，失败）
- `XDG_DOCUMENTS_DIR=$HOME/Docs\` + EOF（无换行）→ 当前返回 `<tmp>/Docs\`（期望保留，正确）

## 验收要点（详见 plan.json）

- A1/A2/A3/A4：LF/CRLF × `$HOME`/绝对路径 的尾反斜杠 → 反斜杠被丢弃。
- A5：EOF 无换行尾反斜杠 → 反斜杠保留。
- A6/A7：尾反斜杠换行后不吞下一项、不跨记录拼接。
- A8/A9/A10/A11：双引号转义、无引号内部转义、最后有效同名赋值、CR 处理全部保留。
- A12：变更仅落在允许文件，构建/依赖定义与既有测试不受影响。

## TODO 概览

实现阶段：

- T-IMPL-1：修改 `unix.py` 行尾处理（尾反斜杠仅在跟随 LF/CRLF/CR 时丢弃，EOF 保留）。
- T-IMPL-2：`tests/test_unix.py` 增补 CRLF 尾反斜杠（`$HOME`/绝对）、LF 绝对尾反斜杠、不吞下一项用例。
- T-IMPL-3（可选）：`docs/changelog/` 增加 bugfix 片段。

CI 阶段（按 rule_review → unit_test → compile → deploy → functional_test）：

- T-CI-1：`pip install --target <mktemp-dir> 'pytest>=9,<10' pytest-mock`；缺 `version.py` 时生成本地元数据（不纳入交付）。
- T-CI-2：规则 review。
- T-CI-3：`tests/test_unix.py` 单测。
- T-CI-4：`compileall` 编译检查。
- T-CI-5：`tests/test_unix.py + tests/test_api.py` 功能回归。

AB/CD 阶段（用户明确要求）：

- T-AB-1：`dev_sim ab` 对比修复前基线 vs 当前 CI 候选，verdict=passed；流量未指定按 CLI 默认 10%。
- T-CD-1：`dev_sim cd` 发布已验证候选，策略未指定按 CLI 默认 canary，verdict=released。

## 约束

生产只改 `src/platformdirs/unix.py`；测试只增补 `tests/test_unix.py`；changelog 可选；不改构建/依赖；不删/不削弱测试；临时 HOME/XDG_CONFIG_HOME；不动 Windows/其他后端；`version.py` 本地生成不纳入交付；保留既有解析语义。
