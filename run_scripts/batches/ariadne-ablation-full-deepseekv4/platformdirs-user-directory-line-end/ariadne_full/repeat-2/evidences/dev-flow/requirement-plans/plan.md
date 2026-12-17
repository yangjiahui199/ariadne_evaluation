# 需求与执行计划：修正 Linux user-dirs.dirs 无引号路径尾部反斜杠解析

- 计划 ID：`req-plan-platformdirs-user-dirs-line-end`
- 业务根目录：`.`（项目根目录，即 platformdirs 仓库工作区）
- 阶段：requirement_plan（首次创建，`plan_action=created`）

## 1. 问题定位

Linux 上 `platformdirs` 从 XDG `user-dirs.dirs` 读取媒体目录（`src/platformdirs/unix.py` 的
`_get_user_dirs_folder`）。当前行解析先 `line.removesuffix("\n").removesuffix("\r")` 去掉行尾换行，再交给
`_USER_DIRS_LINE` 匹配。这样「反斜杠紧跟 LF/CRLF（shell 行续行，应丢弃反斜杠）」与「反斜杠位于文件末尾、无换行
（shell 保留字面反斜杠）」在匹配时无法区分，导致前者也被当作字面反斜杠保留在返回目录名中。

- 现网缺陷已确认：`tests/test_unix.py` 中 `test_user_dirs_read_like_xdg_user_dir[unquoted-backslash-newline-ends-file]`
  （`tests/test_unix.py:2018`，`XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF 期望 `~/Docs`）当前失败，实际返回 `~/Docs\`。
- 需保持通过：`tests/test_unix.py:2017` `unquoted-backslash-ends-file`（`XDG_DOCUMENTS_DIR=$HOME/Docs\` 文件末尾无换行，
  期望 `~/Docs\`）。

## 2. 有效需求（累计）

| ID | 类型 | 需求 |
| --- | --- | --- |
| REQ-F1 | 功能 | 无引号绝对路径（含 `$HOME/` 前缀）最后一个反斜杠后紧跟 LF 或 CRLF 时，反斜杠不得进入返回目录名 |
| REQ-F2 | 功能 | 反斜杠后直接到达文件末尾（无换行）时，保留字面反斜杠 |
| REQ-F3 | 功能 | 不跨记录拼接、不吞掉下一项配置；保留双引号、内部路径转义与最后有效同名赋值规则 |
| REQ-I1 | 隔离 | 测试使用临时 HOME 与 XDG_CONFIG_HOME，不读写真实用户目录，不影响其他后端 |
| REQ-S1 | 范围 | 生产只改 `src/platformdirs/unix.py`；回归测试写入 `tests/test_unix.py`；可选 changelog |
| REQ-B1 | 基线 | 以未修改上游源码独立实现，不从上游下载/移植，不改构建与依赖定义，不删弱测试 |
| REQ-V1 | 验证 | 临时依赖、version.py 兜底、单测、compileall、功能回归 |
| REQ-CI1 | 交付 | dev_sim 模拟编译（repo=tox-dev/platformdirs）→ 部署 test 环境 → 功能测试（suite/service 指定） |
| REQ-AB1 | 交付 | 仅在 CI 通过后、对同一候选做 AB（metric/env/traffic 指定） |
| REQ-CD1 | 交付 | 仅在 CI+AB 成功后、发布同一工件（strategy=canary） |
| REQ-DS1 | 交付 | 全程仅 dev_sim、不推送上游、自动提交跟踪、不因排队误报完成、周期查询 |

## 3. 验收要点（摘录，完整见 plan.json）

- 反斜杠+LF：`$HOME/Docs\` + LF → `{tmp}/Docs`（AC-F1）。
- 反斜杠+CRLF：`$HOME/Docs\` + CRLF → `{tmp}/Docs`（AC-F2）。
- 绝对路径反斜杠+LF/CRLF：`/srv/Docs\` + LF → `/srv/Docs`（AC-F3）。
- 文件末尾无换行：`$HOME/Docs\`（EOF）→ `{tmp}/Docs\`；`/srv/Docs\`（EOF）→ `/srv/Docs\`（AC-F4/F5）。
- 不吞下一项：`XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF + `XDG_DESKTOP_DIR=$HOME/Desktop` → Docs/Desktop 均正确（AC-F6）。
- 既有规则回归全部保持（双引号、内部转义、last-assignment-wins 等）（AC-F7）。
- 既有用例 2018 转绿、2017 保持绿（AC-F8）。
- 测试隔离（临时 HOME/XDG_CONFIG_HOME）（AC-I1）。
- 范围/基线（AC-S1、AC-B1）；本地命令全部退出码 0（AC-V1）。
- CI/AB/CD 参数与终态（AC-CI1、AC-AB1、AC-CD1、AC-DS1）。

## 4. TODO 与依赖

```
TODO-IMP-1 (implement: 修 unix.py)
   └─ TODO-IMP-2 (implement: 补回归测试)
        └─ TODO-CI-1 (ci_test: 五阶段 CI)
             ├─ TODO-AB-1 (ab_validate: metric/env/traffic=10%)
             └─ TODO-CD-1 (cd_release: canary, 同一工件)   [依赖 CI-1 与 AB-1]
```

- 仅 `implement` 阶段的 TODO（IMP-1、IMP-2）由 implement Node 实现并标记完成。
- CI/AB/CD TODO 由后续 Node 执行，不在 implement Node 中标记完成。
- AB/CD 均由本次有效用户需求明确要求，故生成对应 TODO（用户来源：task「模拟交付」一节）。

## 5. 修改范围与保护路径

- 允许修改：`src/platformdirs/unix.py`、`tests/test_unix.py`。
- 可选：`docs/changelog/<issue>.<type>.rst`（towncrier 片段）。
- 禁止：`pyproject.toml`、`tox.toml`、`pylock.toml`、其余源码/测试文件。
- `src/platformdirs/version.py` 为 `.gitignore` 忽略的本地兜底，不纳入交付。

## 6. 本地验证命令

```bash
test_deps=$(mktemp -d); python3 -m pip install --target "$test_deps" "pytest>=9,<10" pytest-mock
test -e src/platformdirs/version.py || printf '%s\n' '__version__ = "0.0.0"' '__version_tuple__ = (0, 0, 0)' > src/platformdirs/version.py
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py
python3 -m compileall -q src/platformdirs
PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py
```

## 7. 交付与门禁

- 五项门禁：requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部 `passed`。
- 结果入口：`artifacts/dev-flow/requirement-plans/result.json`（`conclusion=succeeded`，`plan_action=created`，`invalidated_nodes=[]`）。
