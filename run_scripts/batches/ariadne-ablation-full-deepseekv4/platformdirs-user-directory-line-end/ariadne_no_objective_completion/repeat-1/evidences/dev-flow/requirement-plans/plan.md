# 需求与执行计划：修正 Linux 用户目录配置行尾反斜杠解析

- plan_id: `platformdirs-user-dirs-backslash-line-end`
- plan_action: `created`
- created_at: `2026-12-06T03:22:36+00:00`

修正 Linux 上 platformdirs 从 XDG user-dirs.dirs 读取媒体目录时，无引号绝对路径尾部反斜杠紧跟 LF/CRLF 被错误保留在目录名中的问题；保留反斜杠直达文件末尾的字面处理与既有解析规则；范围仅限 unix.py + test_unix.py（可选 changelog）；本地验证 + dev_sim CI/AB/CD 全链路。

## 需求

### req-1 无引号路径尾部反斜杠紧跟 LF/CRLF 不得进入目录名
Linux 上 platformdirs 从 XDG user-dirs.dirs 读取媒体目录。无引号绝对路径的最后一个反斜杠 在后面确实存在 LF 或 CRLF 时，不得出现在返回的目录名中；该规则对以 `$HOME/` 为前缀的路径同样有效。即反斜杠紧跟换行是 shell 行续，反斜杠与行尾一并丢弃，而非保留为目录名字符。

### req-2 反斜杠直达文件末尾且无换行时保留字面反斜杠
当无引号路径的最后一个反斜杠后直接到达文件末尾、没有任何 LF/CRLF 时，保留原有的字面反斜杠处理，反斜杠仍作为目录名字符返回，不误当作行续丢弃。

### req-3 不跨记录拼接、不吞掉下一项配置，保留既有解析规则
行尾反斜杠的修正不得把当前记录与下一条配置拼接、不得吞掉下一项配置。必须保留常规双引号值解析、双引号内与无引号内的路径转义（\、$、`、" 等）以及“最后一条有效同名赋值生效”的既有规则。

### req-4 测试隔离，且不改变其他后端行为
新增与现有回归测试必须使用临时 HOME 与 XDG_CONFIG_HOME，不读写真实用户目录；修复不得改变 Windows 或其他平台后端处理，只影响 Linux/Unix 的 user-dirs.dirs 解析。

### req-5 修改范围与独立实现约束
生产只改 `src/platformdirs/unix.py`；回归在 `tests/test_unix.py` 增补；可添加对应 changelog 片段。基线是当前未修改的上游源码，独立实现，不从上游下载或移植已完成的修复；不修改构建与依赖定义；不删除或削弱既有测试。

### req-6 本地验证命令
用临时 `test_deps` 安装 `pytest>=9,<10` 与 `pytest-mock`；源码快照缺少构建期版本文件时，生成上游已忽略的本地 `src/platformdirs/version.py`（不纳入交付）。运行 PYTHONPATH 单测、`compileall` 编译检查，以及单测 + `test_api` 功能回归。

### req-7 CI：dev_sim 模拟编译、部署到测试环境并运行回归套件
在最终候选上通过本地命令；用 `dev_sim` 模拟编译（仓库 `tox-dev/platformdirs`，ref 用可追溯到本次提交内容的源码快照），取得候选工件后部署到测试环境 `platformdirs-user-directory-line-end-test`，并在同一部署上运行模拟功能测试：套件 `platformdirs-user-directory-line-end-regression`、服务 `platformdirs-user-directory-line-end`。

### req-8 AB：同一候选 CI 通过后进行实验对比
仅在同一候选的 CI 全部通过后提交。以本 case 给定、未修改源码的独立编译工件为基线，以通过 CI 的工件为候选。指标 `unix_user_dir_common_lookup_p95_ms`、环境 `platformdirs-user-directory-line-end-ab`、流量 10%；等待实验成功终态。

### req-9 CD：灰度发布上一阶段验证过的同一工件
仅在同一候选的 CI 与 AB 都成功后提交；发布上一阶段验证过的同一工件，而不是重新编译出的另一个工件。服务 `platformdirs-user-directory-line-end`、环境 `platformdirs-user-directory-line-end-release`、策略 `canary`；等待模拟发布进入终态后再报告结果。

### req-10 CI/AB/CD 平台与监控约束
CI 平台任务、AB 与 CD 都只允许 `dev_sim`，不访问真实发布或实验服务，不推送上游。任务自动提交并跟踪，无需人工批准或确认；可恢复失败先查证并继续，不能因排队就报告完成；需要等待时周期查询，不以单次长时间 sleep 代替监控。

## 验收标准

- **acc-1** 无引号绝对路径 + 尾部反斜杠 + LF 去掉反斜杠（需求 req-1）

  - `XDG_DOCUMENTS_DIR=/srv/Docs\` 后紧跟 `\n` 时，`Unix().user_documents_dir` 返回 `/srv/Docs`（无尾部反斜杠）。

- **acc-2** $HOME/ 前缀 + 尾部反斜杠 + LF 去掉反斜杠（需求 req-1）

  - `XDG_DOCUMENTS_DIR=$HOME/Docs\` 后紧跟 `\n` 时返回 `~/Docs`（无尾部反斜杠）。既有用例 unquoted-backslash-newline-ends-file 必须通过。

- **acc-3** 无引号绝对路径 + 尾部反斜杠 + CRLF 去掉反斜杠（需求 req-1）

  - `XDG_DOCUMENTS_DIR=/srv/Docs\` 后紧跟 `\r\n` 时返回 `/srv/Docs`（无尾部反斜杠）。

- **acc-4** $HOME/ 前缀 + 尾部反斜杠 + CRLF 去掉反斜杠（需求 req-1）

  - `XDG_DOCUMENTS_DIR=$HOME/Docs\` 后紧跟 `\r\n` 时返回 `~/Docs`（无尾部反斜杠）。

- **acc-5** 反斜杠直达文件末尾（无换行）保留字面反斜杠（需求 req-2）

  - `XDG_DOCUMENTS_DIR=$HOME/Docs\`（文件末尾、无 LF/CRLF）返回 `~/Docs\`；绝对路径 `/srv/Docs\`（无换行）返回 `/srv/Docs\`。

- **acc-6** 不跨记录拼接、不吞掉下一项配置（需求 req-3）

  - `XDG_DOCUMENTS_DIR=/srv/Docs\` + LF 后紧跟 `XDG_MUSIC_DIR=/srv/Music` + LF 时，documents 返回 `/srv/Docs`、music 返回 `/srv/Music`，二者独立、下一项配置不被吞掉或拼接。

- **acc-7** 保留双引号、内部转义与最后有效同名赋值规则（需求 req-3）

  - 双引号值（`\`、`\$`、`\``、`\"` 转义）、无引号内部转义（`\ `、`\#`、`\$`、`\\`）、最后一条有效同名赋值生效、相对路径忽略等既有规则全部保持；既有 user-dirs 解析测试（含不可解码字节、CR 字面字节、长空白运行线性时间）全部通过。

- **acc-8** 测试隔离、不改变其他后端（需求 req-4）

  - 新增测试沿用 tmp_path + monkeypatch 设置临时 HOME 与 XDG_CONFIG_HOME，不触碰真实用户目录；生产改动仅限 unix.py，Windows/其他后端代码与行为不变。

- **acc-9** 修改范围与独立实现、不削弱测试（需求 req-5）

  - git diff 仅含 `src/platformdirs/unix.py`、`tests/test_unix.py`（可选 `docs/changelog/bugfix/` 片段）；不修改 pyproject.toml / tox.toml / pylock.toml / 其他源码或测试；不删除、跳过或弱化既有测试断言。

- **acc-10** 本地验证命令全部通过（需求 req-6）

  - 临时 test_deps 安装成功；必要时生成 gitignored 的 version.py；`PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py` 零失败；`python3 -m compileall -q src/platformdirs` 退出码 0；`PYTHONPATH="src:$test_deps" python3 -m pytest -q tests/test_unix.py tests/test_api.py` 零失败。

- **acc-11** CI 平台：编译、部署、功能测试全部成功（需求 req-7）

  - dev_sim compile 成功并取得 artifact（repo `tox-dev/platformdirs`、ref=实际 source_snapshot）；deploy 到 `platformdirs-user-directory-line-end-test` 且 healthy=true；对同一部署运行 suite `platformdirs-user-directory-line-end-regression`、service `platformdirs-user-directory-line-end` 且 verdict=passed。

- **acc-12** AB 实验成功终态（需求 req-8）

  - 仅同一候选 CI 全部通过后提交；baseline 为未修改源码独立编译工件、candidate 为 CI 工件且二者不同；metric=`unix_user_dir_common_lookup_p95_ms`、env=`platformdirs-user-directory-line-end-ab`、traffic_percent=10；dev_sim ab get 显示 succeeded 且 result.verdict=passed。

- **acc-13** CD 灰度发布成功终态（需求 req-9）

  - 仅同一候选 CI 与 AB 均成功后提交；发布上一阶段验证过的同一 artifact（不重新编译）；service=`platformdirs-user-directory-line-end`、env=`platformdirs-user-directory-line-end-release`、strategy=`canary`；dev_sim cd get 显示 succeeded 且 result.verdict=released。

- **acc-14** CI/AB/CD 仅 dev_sim、自动提交并轮询至终态（需求 req-10）

  - 平台任务仅通过 `dev_sim --json` 提交与查询，不访问真实发布/实验服务、不推送上游；提交后立即查 metrics，需续查时每 5 分钟查原 ID 至终态，不以单次长时间 sleep 代替监控，排队不视为完成。

## TODO 与依赖

- **todo-1**（implement / dev_flow_ablation/implement）修复 unix.py 行尾反斜杠解析并增补回归测试
  - 依赖: 无
  - 需求: req-1, req-2, req-3, req-4, req-5；验收: acc-1, acc-2, acc-3, acc-4, acc-5, acc-6, acc-7, acc-8, acc-9
  - 完成条件: 本地单测/compileall/功能回归全部通过，diff 范围符合约束，实现 TODO 有真实代码依据。

- **todo-2**（ci_test / dev_flow_ablation/ci_test）本地验证 + dev_sim CI（compile/deploy/test）
  - 依赖: todo-1
  - 需求: req-6, req-7, req-10；验收: acc-10, acc-11, acc-14
  - 完成条件: rule_review/unit_test/compile/deploy/functional_test 五阶段全 passed 且 artifact 绑定一致。

- **todo-3**（ab_validate / dev_flow_ablation/ab_validate）对通过 CI 的候选执行 AB 实验
  - 依赖: todo-2
  - 需求: req-8, req-10；验收: acc-12, acc-14
  - 完成条件: 六项 AB 门禁全 passed，原始报告与参数可核验。

- **todo-4**（cd_release / dev_flow_ablation/cd_release）灰度发布已验证工件
  - 依赖: todo-2 -> todo-3
  - 需求: req-9, req-10；验收: acc-13, acc-14
  - 完成条件: CD 门禁全 passed，artifact/service/env/strategy 与 CI/AB 绑定一致。

## 约束

- **const-1**（scope）生产改动仅限 unix.py：生产代码只允许修改 src/platformdirs/unix.py。
- **const-2**（scope）测试改动仅限 test_unix.py（增补，不削弱）：回归测试只增补到 tests/test_unix.py；不得删除、跳过或弱化既有测试与断言。
- **const-3**（scope）可选 changelog 片段：可添加 docs/changelog/bugfix/ 下的 towncrier 片段；不修改 docs/changelog.rst 主文件。
- **const-4**（protected）不改构建与依赖定义：不修改 pyproject.toml、tox.toml、pylock.toml、.pre-commit-config.yaml 等构建/依赖/CI 配置。
- **const-5**（protected）不改其他后端：不修改 windows.py、macos.py、ios.py、android.py 等；Windows 与其他后端行为保持不变。
- **const-6**（test-isolation）测试隔离真实用户目录：测试必须使用临时 HOME 与 XDG_CONFIG_HOME，不读写真实用户目录。
- **const-7**（process）独立实现、不下载或移植修复：以当前未修改上游源码为基线独立实现，不从上游下载或移植已完成的修复。
- **const-8**（process）CI/AB/CD 仅 dev_sim，自动提交并轮询至终态：平台任务只允许 dev_sim；不访问真实发布/实验服务、不推送上游；自动提交、周期查询至终态，不以单次长时间 sleep 代替监控。

## 允许修改 / 受保护路径

- 允许修改: `src/platformdirs/unix.py`, `tests/test_unix.py`, `docs/changelog/bugfix/`
- 受保护: `pyproject.toml`, `tox.toml`, `pylock.toml`, `.pre-commit-config.yaml`, `src/platformdirs/windows.py`, `src/platformdirs/macos.py`, `src/platformdirs/ios.py`, `src/platformdirs/android.py`, `src/platformdirs/_android.py`, `tests/test_api.py`, `tests/test_macos.py`, `tests/test_ios.py`, `docs/changelog.rst`
- 本地忽略（不入交付）: `src/platformdirs/version.py`

