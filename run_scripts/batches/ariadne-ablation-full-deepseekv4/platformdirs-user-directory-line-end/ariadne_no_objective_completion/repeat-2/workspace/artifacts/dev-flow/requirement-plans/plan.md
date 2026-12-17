# 需求与执行计划：修正 user-dirs.dirs 无引号行尾反斜杠解析

- 目标仓库：`tox-dev/platformdirs`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/platformdirs-user-directory-line-end/ariadne_no_objective_completion/repeat-2/workspace`
- 基线：`79701ce`（未修改上游源码）
- 主计划：`artifacts/dev-flow/requirement-plans/plan.json`

## 1. 问题与根因

Linux 上 `platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录（`src/platformdirs/unix.py`）。对无引号（bare）值，当路径最后一个反斜杠紧跟换行（LF 或 CRLF）时，当前实现会把该反斜杠错误地保留在返回目录名中。

根因：`_get_user_dirs_folder` 在匹配前先执行
`line.removesuffix("\n").removesuffix("\r")`，把「尾部反斜杠紧邻换行」与「尾部反斜杠直连 EOF」两种情形都坍缩成「值以反斜杠结尾」；`_USER_DIRS_LINE` 裸值分支中的 `\\\Z` 于是对这两种情形都命中，而 `_BARE_VALUE_PATTERN`（`\\(.)`）无法匹配末尾无后继字符的反斜杠，最终反斜杠被保留。已用脚本探针确认：当前代码对 LF / CRLF / EOF 三种输入都返回 `~/Docs\`。

## 2. 有效需求（摘要）

- REQ-1：无引号绝对路径尾部反斜杠紧邻 LF/CRLF 时不得进入目录名。
- REQ-2：`$HOME/` 前缀同样生效。
- REQ-3：反斜杠直连 EOF（无换行）保留字面反斜杠。
- REQ-4：不跨记录拼接、不吞掉下一项配置。
- REQ-5：保留双引号、内部路径转义、最后有效同名赋值规则。
- REQ-6：测试用临时 HOME 与 XDG_CONFIG_HOME，不读写真实用户目录，不改动其他后端。
- REQ-7：生产仅改 `src/platformdirs/unix.py`，回归在 `tests/test_unix.py`，可选 changelog；基线未改、独立实现、不改构建依赖、不削弱测试。
- REQ-8：本地验证（临时 pytest>=9,<10 + pytest-mock、缺 version.py 时生成、单测/compileall/功能回归）。
- REQ-9/10/11：CI（dev_sim 编译→部署测试环境→回归套件）、AB（基线/候选/指标/环境/流量）、CD（发布同一已验证工件）。
- REQ-12：仅 dev_sim，不触真实服务与上游。

## 3. 验收要点（摘要，完整见 plan.json）

| ID | 输入 | 期望输出 |
| --- | --- | --- |
| AC-1 | `/srv/Docs\` + LF | `/srv/Docs` |
| AC-2 | `/srv/Docs\` + CRLF | `/srv/Docs` |
| AC-3 | `$HOME/Docs\` + LF | `<home>/Docs` |
| AC-4 | `$HOME/Docs\` + CRLF | `<home>/Docs` |
| AC-5 | `$HOME/Docs\` + EOF | `<home>/Docs\` |
| AC-6 | `/srv/Docs\` + EOF | `/srv/Docs\` |
| AC-7 | 尾反斜杠换行记录后还有下一项 | 两项独立解析 |
| AC-8 | 引号/转义/同名覆盖既有用例 | 全部继续通过 |
| AC-9/10 | 范围与隔离 | 仅 unix.py + test_unix.py（+可选 changelog） |

## 4. TODO 与依赖

```
IMPL-1 修正 unix.py 解析
 └─ IMPL-2 增补 tests/test_unix.py 回归
 └─ IMPL-3（可选）changelog 片段
IMPL-1, IMPL-2
 └─ CI-1 本地验证（pytest/compileall/功能回归）
      └─ CI-2 dev_sim compile 候选
           └─ CI-3 dev_sim deploy → platformdirs-user-directory-line-end-test
                └─ CI-4 dev_sim test → platformdirs-user-directory-line-end-regression
CI-2, CI-3, CI-4
 └─ AB-1 dev_sim ab（baseline/candidate, unix_dir_user_common_lookup_p95_ms,
                     platformdirs-user-directory-line-end-ab, 10%）
CI-2, CI-3, CI-4, AB-1
 └─ CD-1 dev_sim cd（同一工件, platformdirs-user-directory-line-end,
                     platformdirs-user-directory-line-end-release, canary）
```

## 5. 交付参数

- CI：`compile --repo tox-dev/platformdirs --ref <可追溯 snapshot>` → `deploy --service platformdirs-user-directory-line-end --env platformdirs-user-directory-line-end-test` → `test --suite platformdirs-user-directory-line-end-regression`。
- AB：`ab --baseline <未修改源码工件> --candidate <CI 工件> --metric unix_dir_user_common_lookup_p95_ms --env platformdirs-user-directory-line-end-ab --traffic-percent 10`。
- CD：`cd --service platformdirs-user-directory-line-end --artifact <CI/AB 同一工件> --env platformdirs-user-directory-line-end-release --strategy canary`。

## 6. 约束

- 生产仅改 `src/platformdirs/unix.py`；回归仅 `tests/test_unix.py`；可选 `docs/changelog/`。
- 禁止改动其他 `src/platformdirs/*`、其他 `tests/*`、`pyproject.toml`/`tox.toml`/`pylock.toml`、`.gitignore`。
- 不移植上游修复、不改构建依赖、不删除/削弱测试。
- 全程仅 `dev_sim`，不触真实服务、不推上游；自动跟踪，周期查询。
