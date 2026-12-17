# Requirement Plan: platformdirs-user-directory-line-end

- plan_id: `platformdirs-user-directory-line-end`
- plan_action: `created`
- created_at: 2026-11-28T17:30:00+00:00
- ab_required: `true`
- cd_required: `true`

## 概要

修复 Linux 上 `platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录时的行尾反斜杠解析：无引号路径最后一个反斜杠紧跟在 LF / CRLF 之前时，不应把该反斜杠留在返回的目录名中；而配置在反斜杠后直接到文件末尾（无换行）时，保留原来的字面反斜杠处理。

## 需求

| ID | 内容 | 来源 |
| --- | --- | --- |
| REQ-1 | 无引号绝对路径尾部反斜杠后确实存在 LF/CRLF 时，该反斜杠不得出现在目录名中；`$HOME/` 前缀同样适用 | task 功能与兼容性 1 |
| REQ-2 | 反斜杠后直接到文件末尾、无换行时，保留原字面反斜杠处理 | task 功能与兼容性 2 |
| REQ-3 | 不跨记录拼接、不吞掉下一项配置；保留双引号、内部路径转义、最后有效同名赋值 | task 功能与兼容性 3 |
| REQ-4 | 测试用临时 HOME 与 XDG_CONFIG_HOME；不读写真实用户目录；不改 Windows/其他后端 | task 功能与兼容性 4 |

## 验收

- ACC-1 (REQ-1)：`XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF → `<tmp-home>/Docs`（无尾部反斜杠）。
- ACC-2 (REQ-1)：绝对路径 `/srv/Docs\` + LF → `/srv/Docs`。
- ACC-3 (REQ-1)：`$HOME/Docs\` + CRLF → `<tmp-home>/Docs`（不吞下一行）。
- ACC-4 (REQ-2)：`$HOME/Docs\` 在 EOF 无换行 → `<tmp-home>/Docs\`（保留字面反斜杠）。
- ACC-5 (REQ-3)：既有 user-dirs 解析用例全部继续通过（双引号转义、无引号转义、last-assignment-wins、相对重赋值忽略、未终止忽略、CRLF 结束符、不可解码字节等）。
- ACC-6 (REQ-4)：新回归使用 `tmp_path` 派生的 HOME/XDG_CONFIG_HOME；`tests/test_unix.py` 与 `tests/test_api.py` 在 Linux 全部通过，且不触碰 Windows/macOS/Android/iOS 后端代码。

## TODO 与依赖

| ID | 类型 | 依赖 | 说明 |
| --- | --- | --- | --- |
| TODO-1 | implement | — | 修 `src/platformdirs/unix.py`：区分“行尾 LF/CRLF 之前的反斜杠（续行，应去掉）”与“EOF 字面反斜杠（保留）”，不改引号值/跨记录行为 |
| TODO-2 | test | TODO-1 | `tests/test_unix.py` 增补 LF/CRLF 尾部反斜杠（`$HOME/` 与绝对路径）+ EOF 无换行字面反斜杠；沿用 `user_dirs_file` 临时 HOME fixture |
| TODO-3 | verify | TODO-1, TODO-2 | 本地命令：临时 pip 依赖 + version.py 生成 + `pytest tests/test_unix.py` + `compileall` + `pytest tests/test_unix.py tests/test_api.py` |
| TODO-4 | ci | TODO-3 | `dev_sim` 编译(仓库 `tox-dev/platformdirs`, ref=内容快照) → 部署 `platformdirs-user-directory-line-end-test` → 功能测试套件 `platformdirs-user-directory-line-end-regression`(服务 `platformdirs-user-directory-line-end`) |
| TODO-5 | ab | TODO-4 | 同一候选 CI 全过之后：基线=未改源码独立编译工件，候选=CI 工件，指标 `unix_user_dir_common_lookup_p95_ms`，环境 `platformdirs-user-directory-line-end-ab`，流量 10%，等待成功终态 |
| TODO-6 | cd | TODO-4, TODO-5 | CI+AB 都成功后：`dev_sim cd` 服务 `platformdirs-user-directory-line-end`、环境 `platformdirs-user-directory-line-end-release`、策略 `canary`，发布同一已验证工件（不重新编译），等待终态 |

## 约束

- 生产只改 `src/platformdirs/unix.py`。
- 回归只增在 `tests/test_unix.py`；towncrier news fragment（`docs/changelog/<type>/<issue>.<type>.rst`）可选。
- 以当前未修改上游源码为基线独立实现；不下载/移植上游修复，不改构建与依赖定义，不删/弱化测试。
- 不改 Windows / macOS / Android / iOS 后端。
- `src/platformdirs/version.py` 仅在缺失时本地生成，已被 `.gitignore` 忽略，不纳入交付。

## 交付（全程 `dev_sim`，不访问真实发布/实验服务，不推送上游）

- **CI**：本地命令在最终候选通过 → `dev_sim compile`(repo `tox-dev/platformdirs`, ref 可追溯本提交内容快照) → `dev_sim deploy` 到 `platformdirs-user-directory-line-end-test` → 同一就绪部署上 `dev_sim test` 套件 `platformdirs-user-directory-line-end-regression`。
- **AB**：CI 全过后提交，指标 `unix_user_dir_common_lookup_p95_ms`、环境 `platformdirs-user-directory-line-end-ab`、流量 10%，等待成功终态。
- **CD**：CI+AB 都成功后提交，服务 `platformdirs-user-directory-line-end`、环境 `platformdirs-user-directory-line-end-release`、策略 `canary`，发布同一已验证工件，等待终态。

## 基线观察（本阶段复核）

`PYTHONPATH=src:<temp-deps> python3 -m pytest -q tests/test_unix.py -k unquoted-backslash` 结果：`unquoted-backslash-newline-ends-file` 失败（返回尾随反斜杠），`unquoted-backslash-ends-file` 通过（EOF 字面反斜杠已正确）。即基线 `unix.py` 在 LF 前留下了尾部反斜杠，正是要修的点。
