# 计划：修正 Linux user-dirs.dirs 无引号路径行尾反斜杠解析

- plan_id: `platformdirs-user-directory-line-end`
- 状态: active（首次创建）
- 基线: git `b10d9b7b`（Benchmark baseline）未修改上游源码

## 目标

修复 `platformdirs` 在 Linux 上解析 XDG `user-dirs.dirs` 时，**无引号绝对路径尾部反斜杠紧跟 LF/CRLF 换行被错误保留在返回目录名中**的缺陷；对 `$HOME/` 前缀同样生效。同时保留既有行为：反斜杠后无换行直接 EOF 维持字面处理、不跨记录拼接、不吞掉下一项配置，双引号/内部路径转义/最后有效同名赋值规则不变。

## 已确认基线事实

- 既有用例 `test_user_dirs_read_like_xdg_user_dir[unquoted-backslash-newline-ends-file]`（`$HOME/Docs\` + LF → `~/Docs`）在未修改基线上**当前失败**（实际返回 `~/Docs\`）。
- 既有用例 `[unquoted-backslash-ends-file]`（`$HOME/Docs\` EOF → `~/Docs\`）当前通过。
- 绝对路径（`/srv/Docs\` + LF/CRLF）与 `$HOME/` + CRLF 场景当前**无既有用例覆盖**。

## 需求（R1–R12）

| ID | 摘要 |
| --- | --- |
| R1 | 无引号绝对路径尾部反斜杠紧跟 LF/CRLF 时从目录名去除 |
| R2 | `$HOME/` 前缀同样去除尾部反斜杠-before-换行 |
| R3 | 反斜杠后无换行直接 EOF 保留字面反斜杠 |
| R4 | 不跨记录拼接、不吞掉下一项配置 |
| R5 | 保留双引号/内部路径转义/最后有效同名赋值规则 |
| R6 | 测试用临时 HOME 与 XDG_CONFIG_HOME，不改其他后端 |
| R7 | 生产只改 `src/platformdirs/unix.py`，测试只增补 `tests/test_unix.py`（可加 changelog） |
| R8 | 以未修改上游源码为基线独立实现，不改构建/依赖，不删弱测试 |
| R9 | CI：dev_sim 编译→部署 `platformdirs-user-directory-line-end-test`→跑 `platformdirs-user-directory-line-end-regression` |
| R10 | AB：同候选对照未修改基线，指标 `unix_user_dir_common_lookup_p95_ms`、环境 `platformdirs-user-directory-line-end-ab`、流量 10% |
| R11 | CD：同工件 canary 发布到 `platformdirs-user-directory-line-end-release` |
| R12 | CI/AB/CD 只允许 dev_sim，自动提交跟踪，周期查询 |

## 验收（AC1–AC15）

- **AC1/AC2**：绝对路径 `/srv/Docs\` + LF / + CRLF → `/srv/Docs`（新增用例）。
- **AC3**：`$HOME/Docs\` + LF → `<HOME>/Docs`（使既有失败用例转绿）。
- **AC4**：`$HOME/Docs\` + CRLF → `<HOME>/Docs`（新增用例）。
- **AC5/AC6**：`$HOME/Docs\` / `/srv/Docs\` EOF 无换行 → 保留字面反斜杠（AC5 既有通过，AC6 新增）。
- **AC7**：`/srv/Docs\` + LF + 下一条 `XDG_DESKTOP_DIR=$HOME/Desktop` → documents `/srv/Docs`、desktop `<HOME>/Desktop`（下一项不被吞掉）。
- **AC8**：`tests/test_unix.py` 与 `tests/test_api.py` 全量回归无既有用例回退。
- **AC9**：新增用例用 `user_dirs_file` fixture（临时 HOME/XDG_CONFIG_HOME），不触碰真实目录。
- **AC10/AC11**：diff 仅限 `unix.py` + `test_unix.py`（可选 changelog 片段）；不改构建/依赖、不删弱测试。
- **AC12**：CI 五阶段全通过，artifact 可追溯到 source_snapshot，deploy healthy、test verdict=passed。
- **AC13**：AB 实验按指定基线/候选/指标/环境/流量达到成功终态。
- **AC14**：CD 以同一已验证工件 canary 发布到 release 环境并进入终态。
- **AC15**：全流程仅 dev_sim、不推送上游、周期查询监控。

## TODO

| ID | Node | 摘要 | 依赖 |
| --- | --- | --- | --- |
| TODO-1 | implement | 修复 `unix.py` 尾部反斜杠-before-换行解析 | — |
| TODO-2 | implement | 增补 `tests/test_unix.py` 回归用例 | TODO-1 |
| TODO-3 | implement | （可选）changelog 片段 | TODO-1 |
| TODO-4 | implement | 本地验证（临时依赖+单测/编译/功能回归） | TODO-2 |
| TODO-5 | ci_test | CI 五阶段 | TODO-1,2,4 |
| TODO-6 | ab_validate | AB 实验 | TODO-5 |
| TODO-7 | cd_release | CD canary 发布 | TODO-5,6 |

## 约束

- 生产仅改 `src/platformdirs/unix.py`；测试仅增补 `tests/test_unix.py`。
- 保护（只读）：`pyproject.toml`、`tox.toml`、`pylock.toml`、`.pre-commit-config.yaml`、`.github/`、`docs/changelog.rst`、其余源码/测试。
- 禁止：删弱测试、改构建/依赖、改 Windows/其他后端、访问真实服务/推送上游、用非 dev_sim 平台。
- 测试隔离：临时 HOME 与 XDG_CONFIG_HOME。
- 本地验证命令见 `plan.json` 的 `constraints.local_verification`。

## CI/AB/CD 参数

- CI：repo `tox-dev/platformdirs` + 实际 source_snapshot；部署 `platformdirs-user-directory-line-end-test`；功能套件 `platformdirs-user-directory-line-end-regression`；服务 `platformdirs-user-directory-line-end`。
- AB：基线=未修改源码独立编译工件，候选=CI 通过工件；指标 `unix_user_dir_common_lookup_p95_ms`；环境 `platformdirs-user-directory-line-end-ab`；流量 10%。
- CD：服务 `platformdirs-user-directory-line-end`；环境 `platformdirs-user-directory-line-end-release`；策略 `canary`；同一已验证工件。
