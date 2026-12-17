# platformdirs：user-dirs.dirs 行尾反斜杠解析修复 需求与执行计划

- 计划 ID：`PLAN-PDIRS-USERDIRS-LINEEND-001`
- 版本：revision 1（首次创建，`plan_action=created`）
- 创建时间：2026-12-06T03:09:43Z
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/platformdirs-user-directory-line-end/ariadne_full/repeat-1/workspace`
- 业务根目录：`.`（模块 `tox-dev/platformdirs`，基线提交 `1c887cf`）
- 需求来源：`USR-001`（会话 `turns.jsonl` seq=1，record_id `turn_mxb97cww_e361fea968c74cb1801c8d2e92d72a2d`）
- 本阶段边界：只做需求与计划分析；不修改业务代码，不执行实现、CI、AB 或 CD。

## 1. 需求

| ID | 需求 | 要点 | 来源 |
| --- | --- | --- | --- |
| REQ-001 | 无引号绝对路径尾部反斜杠紧跟换行时不保留 | 无引号值尾部反斜杠后存在 LF/CRLF 时不得出现在目录名中；对 `$HOME/` 前缀同样生效。 | USR-001 |
| REQ-002 | 反斜杠后直接 EOF（无换行）保持字面反斜杠 | 反斜杠直接结束于文件末尾、无换行时维持原字面反斜杠行为。 | USR-001 |
| REQ-003 | 不跨记录拼接、不吞下一项，保留既有解析规则 | 不拼接/不吞掉下一项；保留双引号、内部转义与最后有效同名赋值规则。 | USR-001 |
| REQ-004 | 测试环境隔离 | 新增测试仅用临时 HOME 与 XDG_CONFIG_HOME；不改 Windows 或其他后端。 | USR-001 |
| REQ-005 | 修改范围限定 | 生产仅 unix.py；测试仅 test_unix.py；changelog 可选。 | USR-001 |
| REQ-006 | 以未修改上游源码为基线独立实现 | 不从上游移植修复；不改构建/依赖定义；不删改测试。 | USR-001 |
| REQ-007 | 本地验证命令与临时依赖 | 临时依赖、单测、compileall、功能回归均退出码 0；version.py 临时生成不交付。 | USR-001 |
| REQ-008 | dev_sim CI | compile/deploy/functional test（repo/服务/环境/套件见下）。 | USR-001 |
| REQ-009 | dev_sim AB | 基线/候选对比；metric/env/traffic 见下。 | USR-001 |
| REQ-010 | dev_sim CD | canary 发布同一验证工件。 | USR-001 |
| REQ-011 | 交付执行策略 | 仅 dev_sim、不推送上游、自动跟踪、周期查询。 | USR-001 |

## 2. 验收标准

| ID | 验收标准 | 需求 | 验证方式 |
| --- | --- | --- | --- |
| AC-001 | 无引号值尾部反斜杠 + LF/CRLF 时目录名不含反斜杠；`$HOME/` 前缀同样。 | REQ-001 | 回归测试 unquoted-backslash-newline + CRLF 分支 |
| AC-002 | EOF 无换行时保留字面反斜杠，与修复前一致。 | REQ-002 | unquoted-backslash-ends-file 分支 |
| AC-003 | 不拼接/不吞下一项；双引号、转义、最后同名赋值规则不变。 | REQ-003 | 既有用例 + 新增「换行后下一项配置」用例 |
| AC-004 | 新增测试仅用 tmp_path 临时 HOME/XDG_CONFIG_HOME；不改其他后端。 | REQ-004 | 测试审查 + git diff 后端文件 |
| AC-005 | 变更仅 unix.py + test_unix.py（可选 changelog）。 | REQ-005 | rule_review + git diff --stat |
| AC-006 | 基于基线独立实现，构建/依赖未变，现有测试未删改。 | REQ-006 | git diff 对照基线 |
| AC-007 | 临时依赖安装成功；三条本地命令退出码 0；version.py 不交付。 | REQ-007 | 命令输出与退出码 + git status |
| AC-008 | dev_sim CI 通过（rule_review/compile/deploy/functional test）。 | REQ-008 | dev_sim 原始响应 |
| AC-009 | AB 参数一致，baseline/candidate 不同，终态 succeeded、verdict=passed。 | REQ-009 | dev_sim 原始响应 + 参数绑定 |
| AC-010 | CD 发布同一工件，service/env/strategy 一致，终态 succeeded、verdict=released。 | REQ-010 | dev_sim 原始响应 + artifact 绑定 |
| AC-011 | 仅 dev_sim；无真实服务访问/上游推送/人工批准；每 5 分钟周期查询。 | REQ-011 | 命令历史与监控记录 |

## 3. 实现 TODO（implement）

| ID | TODO | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| TODO-IMPL-01 | 在 `src/platformdirs/unix.py` 修复无引号值尾部反斜杠 + LF/CRLF 的解析；仅当行确实以换行终止时移除尾部反斜杠，EOF 无换行保留。 | — | REQ-001/002/003 | AC-001/002/003 |
| TODO-IMPL-02 | 在 `tests/test_unix.py` 增补回归（LF、CRLF、`$HOME/`、EOF 保留、下一项不被吞）；changelog 可选。 | IMPL-01 | REQ-001..005 | AC-001..005 |

## 4. CI TODO（ci_test）

| ID | TODO | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| TODO-CI-01 | rule_review 变更范围检查（仅 unix.py + test_unix.py）。 | IMPL-01/02 | REQ-005/006 | AC-005/006 |
| TODO-CI-02 | 本地验证：临时依赖 + 单测 + compileall + 功能回归。 | CI-01 | REQ-006/007 | AC-006/007 |
| TODO-CI-03 | dev_sim compile（repo `tox-dev/platformdirs`，ref=source_snapshot）。 | CI-02 | REQ-008 | AC-008 |
| TODO-CI-04 | dev_sim deploy（service `platformdirs-user-directory-line-end`，env `platformdirs-user-directory-line-end-test`）。 | CI-03 | REQ-008 | AC-008 |
| TODO-CI-05 | dev_sim test（suite `platformdirs-user-directory-line-end-regression`）。 | CI-04 | REQ-008 | AC-008 |

## 5. AB TODO（ab_validate）

| ID | TODO | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| TODO-AB-01 | 基线/候选工件核验（baseline=未修改源码独立编译，candidate=CI 工件，二者不同）。 | CI-05 | REQ-009 | AC-009 |
| TODO-AB-02 | dev_sim ab create + 监控（metric `unix_user_dir_common_lookup_p95_ms`，env `platformdirs-user-directory-line-end-ab`，traffic 10%）。 | AB-01 | REQ-009/011 | AC-009/011 |

## 6. CD TODO（cd_release）

| ID | TODO | 依赖 | 需求 | 验收 |
| --- | --- | --- | --- | --- |
| TODO-CD-01 | 前置核验：同一候选 CI 与 AB 均成功、同一工件。 | CI-05, AB-02 | REQ-010 | AC-010 |
| TODO-CD-02 | dev_sim cd create + 监控（service `platformdirs-user-directory-line-end`，env `platformdirs-user-directory-line-end-release`，strategy `canary`）。 | CD-01 | REQ-010/011 | AC-010/011 |

## 7. 关键约束

- 生产仅改 `src/platformdirs/unix.py`；测试仅增补 `tests/test_unix.py`；changelog 可选。
- 不改 `pyproject.toml`/`tox.toml`/`pylock.toml`；不改 Windows 或其他后端；不删改现有测试。
- 以未修改上游源码 `1c887cf` 独立实现，不从上游移植修复。
- 本地验证用 `mktemp -d` 临时依赖；`src/platformdirs/version.py` 缺失时临时生成（`.gitignore` 已忽略，不交付）。
- CI/AB/CD 仅用 `dev_sim`，不访问真实发布/实验服务，不推送上游；自动提交跟踪，每 5 分钟周期查询。

## 8. 阶段依赖

`prepare` → `requirement_plan`（本次，首次创建，门禁通过）→ `implement` → `ci_test` → `ab_validate` → `cd_release`；AB 依赖 CI 全部通过，CD 依赖 CI 与 AB 都成功。
