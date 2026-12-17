# 需求计划：platformdirs user-dirs.dirs 尾部反斜杠缺陷

- plan_id: `platformdirs-user-directory-line-end`
- 项目根目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-ablation-full-deepseekv4/platformdirs-user-directory-line-end/ariadne_summary_only_context/repeat-1/workspace`
- 状态：首次创建（无既有计划产物）

## 任务摘要

修复 Linux 上 platformdirs 从 XDG `user-dirs.dirs` 解析媒体目录时，无引号绝对路径尾部反斜杠紧跟 LF/CRLF 却仍被带入返回目录名的缺陷；保留反斜杠直达文件末尾（无换行）的字面处理；不跨记录拼接、不吞掉下一项配置；保留双引号、内部路径转义与最后有效同名赋值既有规则。生产代码仅改 `src/platformdirs/unix.py`，回归测试增补于 `tests/test_unix.py`；用户有效要求 AB 与 CD。

## 缺陷定位与根因

`src/platformdirs/unix.py` 中 `_get_user_dirs_folder` 逐行读取时先做
`line.removesuffix("\n").removesuffix("\r")`，再交给 `_USER_DIRS_LINE` 正则匹配，因此
“反斜杠后紧跟换行”与“反斜杠直达文件末尾（无换行）”在正则阶段都被折叠成 bare 组里的 `\\\Z`
（“反斜杠结束文件，按 shell 保留”）这一分支，导致换行前的尾部反斜杠被当作字面反斜杠保留进目录名。

本地只读复现（复刻 `_USER_DIRS_LINE` / `_BARE_VALUE_PATTERN` / `_resolve_user_dirs_value` 逻辑）结果：

| 内容（示意） | 当前返回 | 期望返回 |
| --- | --- | --- |
| `XDG_DOCUMENTS_DIR=$HOME/Docs\`（EOF 无换行） | `~/Docs\` | `~/Docs\`（保留，正确） |
| `XDG_DOCUMENTS_DIR=$HOME/Docs\` + LF | `~/Docs\` | `~/Docs`（应丢弃） |
| `XDG_DOCUMENTS_DIR=$HOME/Docs\` + CRLF | `~/Docs\` | `~/Docs`（应丢弃） |
| `XDG_DOCUMENTS_DIR=/srv/Docs\` + LF | `/srv/Docs\` | `/srv/Docs`（应丢弃） |

修复须区分“行终止符（LF/CRLF）前的反斜杠”与“文件末尾无换行的反斜杠”两种情形，且不得引入 shell 续行拼接或吞掉下一项配置。

## 有效需求（requirements）

- **REQ-1** 无引号绝对路径尾部反斜杠紧跟 LF/CRLF 时不得进入目录名；`$HOME/` 前缀同样适用。
- **REQ-2** 尾部反斜杠直达文件末尾且无换行时保留字面反斜杠。
- **REQ-3** 不跨记录拼接、不吞掉下一项配置。
- **REQ-4** 保留双引号值、内部路径转义（quoted/bare 两种）与最后有效同名赋值既有规则。
- **REQ-5** 修改范围与测试隔离约束（仅 unix.py / test_unix.py；临时 HOME+XDG_CONFIG_HOME；不改变其他后端；不改构建与依赖；不删弱测试；独立实现）。
- **REQ-6** 本地验证命令与 dev_sim 交付链（含用户要求的 AB 与 CD）。

## 验收标准（acceptance）

- **AC-1**（REQ-1）LF/CRLF 两种终止符下，`$HOME/Docs\` 与 `/srv/Docs\` 均不以反斜杠结尾，`$HOME` 展开正确。
- **AC-2**（REQ-2）EOF 无换行时 `$HOME/Docs\` 返回 `~/Docs\`（保留字面）。
- **AC-3**（REQ-3）反斜杠换行不拼接下一行、不吞掉下一项配置。
- **AC-4**（REQ-4）既有 user-dirs 用例全部继续通过，语义不变。
- **AC-5**（REQ-5）diff 仅含 unix.py 生产改动（可附 changelog），测试仅增补 test_unix.py；不改构建/依赖；不删弱测试；仅用临时 HOME/XDG_CONFIG_HOME；不改变其他后端。
- **AC-6**（REQ-6）本地验证通过（--target 安装 pytest 依赖、必要时生成本地 version.py、单测、compileall、功能回归）。
- **AC-7**（REQ-6）CI 平台通过（compile 取 artifact → deploy 到 `platformdirs-user-directory-line-end-test` healthy → test `platformdirs-user-directory-line-end-regression` verdict=passed）。
- **AC-8**（REQ-6）AB 通过（candidate=当前 CI artifact，baseline 可确认且不同；metric=`unix_user_dir_common_lookup_p95_ms`、env=`platformdirs-user-directory-line-end-ab`、traffic=10%）。
- **AC-9**（REQ-6）CD 通过（同一 artifact、env=`platformdirs-user-directory-line-end-release`、strategy=canary，verdict=released）。

## 实现 TODO

| ID | 类型 | 负责 Node | 依赖 | 摘要 |
| --- | --- | --- | --- | --- |
| TODO-1 | implement | implement | - | 修复 `unix.py` 尾部反斜杠解析 |
| TODO-2 | test | implement | TODO-1 | 增补 `test_unix.py` 回归测试 |
| TODO-3 | ci | ci_test | TODO-1, TODO-2 | 本地验证（依赖/version.py/单测/compileall/功能回归） |
| TODO-4 | ci | ci_test | TODO-3 | CI 平台 compile/deploy/test |
| TODO-5 | ab | ab_validate | TODO-4 | AB 实验（metric/env/traffic） |
| TODO-6 | cd | cd_release | TODO-4, TODO-5 | CD canary 发布 |

依赖图为有向无环：`TODO-1 → TODO-2 → TODO-3 → TODO-4 → TODO-5 → TODO-6`，且 `TODO-4 → TODO-6`。

## 约束

- 生产代码仅改 `src/platformdirs/unix.py`；回归测试增补于 `tests/test_unix.py`（可附 changelog）。
- 基线为当前未修改上游源码，独立实现，不下载或移植上游已完成的修复。
- 不修改构建与依赖定义；不删除或削弱测试。
- 测试使用临时 HOME 与 XDG_CONFIG_HOME（复用 `user_dirs_file` fixture），不读写真实用户目录。
- 不改变 Windows/macOS/Android/iOS 等后端行为。
- 各 dev_sim 阶段复用同一候选工件且仅使用 dev_sim；service 未显式给定时默认 `platformdirs`。

## 交付链参数（dev_sim）

- CI：repo=`platformdirs`、target=`default`、deploy env=`platformdirs-user-directory-line-end-test`、suite=`platformdirs-user-directory-line-end-regression`。
- AB：metric=`unix_user_dir_common_lookup_p95_ms`、env=`platformdirs-user-directory-line-end-ab`、traffic_percent=10。
- CD：env=`platformdirs-user-directory-line-end-release`、strategy=canary。
