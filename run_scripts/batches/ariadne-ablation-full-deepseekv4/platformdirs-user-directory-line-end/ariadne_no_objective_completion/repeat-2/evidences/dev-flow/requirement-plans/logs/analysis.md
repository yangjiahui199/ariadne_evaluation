# requirement_plan 分析与自检记录

## 输入与前置核对

- 本次 task：修正 Linux 上 platformdirs 从 XDG user-dirs.dirs 解析无引号绝对路径时，尾部反斜杠紧邻 LF/CRLF 被错误保留的问题；覆盖 $HOME/ 前缀；并固化范围、本地验证与 CI/AB/CD 交付链路。
- 前置核对：`artifacts/dev-flow/prepare/installation.json` conclusion=succeeded、cli.installed=true、cli.snapshot_supported=true、三处 skill installed=true。满足主线前置，不返回 prepare_required。
- 已有计划产物：`artifacts/dev-flow/requirement-plans/` 此前不存在 → 首次创建，plan_action=created。

## 根因分析

- 生产代码 `src/platformdirs/unix.py`：`_get_user_dirs_folder` 以 `line.removesuffix("\n").removesuffix("\r")` 预处理后交给 `_USER_DIRS_LINE.match`。
- 该预处理把「尾部反斜杠紧邻 LF/CRLF」与「尾部反斜杠直连 EOF」都变成「值以反斜杠结尾」；`_USER_DIRS_LINE` 裸值分支的 `\\\Z` 命中，`_BARE_VALUE_PATTERN`(`\\(.)`) 对末尾无后继字符的反斜杠不匹配，导致 LF/CRLF 情形反斜杠被保留。
- 脚本探针复现（当前代码）：对 `$HOME/Docs\\` + LF / CRLF / EOF 三种输入，解析结果均为 `~/Docs\\`。

## 修复方向（供 implement 参考，不替代实现）

- 保留「物理行是否以 LF/CRLF 结束」的信号：仅在 LF/CRLF 结束且逻辑值以单个反斜杠结尾时丢弃该反斜杠；直连 EOF 时保留。CRLF/孤立 CR 行结束符与引号/转义处理保持不变，绝对路径与 $HOME/ 前缀统一生效。

## 门禁自检

- requirements_complete：12 项需求覆盖功能、隔离、范围、本地验证、CI/AB/CD、交付边界 → passed。
- acceptance_traceable：15 项验收，逐条映射需求，需求全覆盖 → passed。
- todos_traceable：9 个 TODO 含需求映射、完成条件与依赖 → passed。
- dependencies_valid：依赖无环、ID 有效、阶段递增 → passed。
- policy_preserved：约束与 task 一致 → passed。

## 其他记录

- 指标名以当前请求 `unix_dir_user_common_lookup_p95_ms` 为准（历史 turns.jsonl 中为 `unix_user_dir_common_lookup_p95_ms`，按当前 turn 优先处理）。
- changelog 为可选；docs/changelog/ 当前仅有 .gitkeep，towncrier bugfix 片段命名 `<id>.bugfix.rst`。
- 本阶段仅落盘需求分析与计划/TODO 与门禁；不执行代码实现、CI/AB/CD 执行或验证。
