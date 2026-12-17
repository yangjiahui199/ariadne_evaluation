# 需求与执行计划：修正 Linux 用户目录配置行尾的反斜杠解析

- plan_id: `plan-platformdirs-user-directory-line-end`
- plan_action: `created`
- created_at: 2026-11-28T09:00:22Z

## 摘要

Linux 上 `platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录时，无引号路径最后一个反斜杠紧跟 LF/CRLF 换行会被错误地保留在返回路径中（例如 `XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF 当前解析为 `~/Docs\`，应为 `~/Docs`）。

修复目标：尾部反斜杠仅在**确实跟随 LF 或 CRLF 换行**时被丢弃；在反斜杠后直接到文件末尾（无换行）时保留原字面处理；不跨记录拼接、不吞掉下一项配置，并保留常规双引号、内部转义与最后有效同名赋值规则。

## 现状核验

- 准备阶段 `artifacts/dev-flow/prepare/installation.json` 已成功（cli.snapshot_supported=true，三处 skill installed=true）。
- 现有回归测试 `tests/test_unix.py::test_user_dirs_read_like_xdg_user_dir[unquoted-backslash-newline-ends-file]`（期望 `~/Docs`）当前**失败**，精确暴露该缺陷；`unquoted-backslash-ends-file`（期望 `~/Docs\`）当前通过，为需保留的字面反斜杠行为。

## 业务根目录与快照范围

- worktree_root: `.`
- source: `src/platformdirs` + `pyproject.toml` + `tox.toml` + `pylock.toml`
- test: `tests`
- review: `.`
- 受保护路径（不得修改）：`src/platformdirs/{windows,macos,android,ios,api,_xdg,_runtime,__init__}.py`、`pyproject.toml`、`tox.toml`、`pylock.toml`、`.github`

## 需求

| ID | 需求 |
| --- | --- |
| REQ-1 | 无引号路径尾部反斜杠后确实存在 LF/CRLF 时不得出现在目录名中；对绝对路径与 `$HOME/` 前缀都有效 |
| REQ-2 | 反斜杠后直接到文件末尾（无换行）时保留原字面反斜杠处理 |
| REQ-3 | 不跨记录拼接/吞掉下一项配置；保留双引号、内部转义、最后有效同名赋值规则 |
| REQ-4 | 测试用临时 HOME 与 XDG_CONFIG_HOME，不读写真实用户目录，不改 Windows/其他后端 |
| REQ-5 | 生产仅改 `src/platformdirs/unix.py`，回归增补 `tests/test_unix.py`；本地单测/编译/功能回归通过 |
| REQ-6 | CI：本地命令 + dev_sim 编译(仓库 tox-dev/platformdirs)→部署测试环境→同部署功能测试 |
| REQ-7 | AB：CI 通过后，以给定未修改源码工件为基线、CI 工件为候选，指标/环境/流量按指定，等终态 |
| REQ-8 | CD：CI 与 AB 都成功后，发布同一工件，服务/环境/策略按指定，等终态 |

## 验收点（关键）

- AC-1/AC-2：绝对路径 + 尾部反斜杠 + LF/CRLF → `/srv/Docs`（反斜杠丢弃）
- AC-3/AC-4：`$HOME/` 路径 + 尾部反斜杠 + LF/CRLF → `~/Docs`（反斜杠丢弃）
- AC-5：反斜杠直接到文件末尾无换行 → `~/Docs\`（字面反斜杠保留）
- AC-6：不跨记录拼接、不吞掉下一项配置
- AC-7：双引号/内部转义/最后有效同名赋值保持既有行为
- AC-8：临时 HOME/XDG_CONFIG_HOME 隔离，其他后端不变
- AC-9：三条本地验证命令退出码 0
- AC-10：CI 五阶段全 passed（repo=tox-dev/platformdirs，env=platformdirs-user-directory-line-end-test，suite=platformdirs-user-directory-line-end-regression，service=platformdirs-user-directory-line-end）
- AC-11：AB 终态 succeeded/verdict=passed（metric=unix_user_dir_common_lookup_p95_ms，env=platformdirs-user-directory-line-end-ab，traffic=10%）
- AC-12：CD 终态 succeeded/verdict=released（service=platformdirs-user-directory-line-end，env=platformdirs-user-directory-line-end-release，strategy=canary，同一工件）

## TODO 与依赖

```
TODO-implement ──> TODO-ci ──> TODO-ab ──> TODO-cd
                                   └─────> (CD 同时依赖 CI 与 AB)
```

- `TODO-implement`（implement）：修 unix.py + 增补回归测试
- `TODO-ci`（ci_test）：五阶段 CI，本地命令见下
- `TODO-ab`（ab_validate）：AB 实验（用户要求）
- `TODO-cd`（cd_release）：canary 发布（用户要求）

### 本地验证命令

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock
test -e src/platformdirs/version.py || printf '%s\n' '__version__ = "0.0.0"' '__version_tuple__ = (0, 0, 0)' > src/platformdirs/version.py
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py
python3 -m compileall -q src/platformdirs
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py
```

覆盖率：任务未给定阈值，报告真实覆盖率，不编造阈值。

## 调度决定

- `ab_required = true`（用户任务明确要求 AB 实验）
- `cd_required = true`（用户任务明确要求 canary 发布）
