# rule_review 报告（attempts/0005）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，本轮 turn6 覆盖 req-19「表达式入口」、req-20「用法/表达式错误守卫」、req-21「README 文档」、req-22「回归测试」）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`（运行产物与生成物）
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 本轮（turn6）三组快照均用 `dev_sim snapshot`（CLI 0.2.9）对当前工作区重新计算：
  - source_snapshot：`5c276efdb31176513c1ca7f14daca6c69fecdad2ea5016d04e7f4e277b1f74b5`（entry_count=3）
  - test_snapshot：`c27a087e60e8fc9a60e5751f297142cae6936b6cb65f22c40777d418120ee2be`（entry_count=25）
  - review_snapshot：`bce9b0082a4d3883d51125f3e4b4f95ead233641a7aa8df9ccdd6a23df5910c4`（entry_count=111）
  - 生成时间：2026-12-05T15:12:12Z（三组同一时刻计算，落盘后复核未漂移）

source_snapshot 较 turn5（attempts/0004 的 `f98593bb…`）发生变化——本轮改动了 `jp.go`（runMain 顶部新增 --jsonl 用法守卫）；test_snapshot 较 turn5（`f5b54465…`）发生变化——本轮改动了 `jp_test.go`（新增 12 个 CLI 级回归测试）；review_snapshot entry_count 仍为 111（与 turn5 相同），证明本轮仅内容修改、无文件新增/删除，且根目录 `coverage.out` 已保存到 `artifacts/`（排除区）并从业务根移除，未污染 review 范围。

## turn6 增量真实差异

通过将 turn5 的 `jp.go`/`jp_test.go`/`README.md` 从当前版本减去本轮改动重构、再与当前文件做 `diff -u` 得到（完整见 `changes.diff`，jp.go 15 行 `+`、README.md 47 行 `+`、jp_test.go 约 189 行 `+`/`-`），逐行核对如下：

1. **jp.go**：仅在 `runMain` 顶部（表达式解析之前、任何输入读取之前）新增 `if c.Bool("jsonl")` 用法守卫块：
   - `c.Bool("ast")` 为 true → `errMsg("--ast cannot be used with --jsonl")` 返回 1；
   - `c.Bool("unquoted")` 为 true（含 JP_UNQUOTED 环境变量实际开启）→ `errMsg("--unquoted cannot be used with --jsonl")` 返回 1；
   - `c.String("expr-file") != "" && len(c.Args()) > 0` → `errMsg("cannot specify both an expression argument and --expr-file with --jsonl")` 返回 1。
   表达式入口（`-e` 优先读取、无入口报错、文件不可读报错）复用顶部既有共享逻辑（基线已有），未重复实现；`--unquoted=false` 因 `c.Bool("unquoted")` 为 false 不触发守卫；旧单文档模式路径（`--ast` 打印 AST、`--unquoted`/`--unquoted=false` 去引号与否、`-e` 优先）保持不变。

2. **README.md**：新增 `## JSON Lines (--jsonl) Mode` 章节 + `### Exit codes` 表，逐项覆盖 req-21/acc-29：输入方式（stdin 或 -f/--filename 逐行、每行一个完整 JSON 文档）、流式输出（按序逐行紧凑 JSON、null 输出字面量 null、即时写出）、空白行处理（跳过但计入物理行号）、字节长度限制（--max-record-bytes=N 默认 1048576、范围 1..67108864、按原始字节不含 LF/CRLF、超长为记录错误）、stop/skip 策略（--on-error=stop|skip 默认 stop）、退出码（0=成功、1=用法或表达式错误、2=记录错误、3=流读写错误）；并注明 --ast 与实际开启的 --unquoted 不能与 --jsonl 组合、--unquoted=false 不算开启。

3. **jp_test.go**：新增 12 个 CLI 级回归测试（走真实 jp 二进制），并将 `runJP` 抽取为 `runJPEnv`（支持注入环境变量，用于 JP_UNQUOTED 用例）、新增 `writeTempExprFile` 临时表达式文件辅助（`t.Cleanup` 清理）。12 个测试为：
   - 表达式入口：`TestCLIJSONLExprFile`、`TestCLIJSONLExprFileLongFlag`、`TestCLIJSONLExprBothEntriesRejected`、`TestCLIJSONLExprFileMissing`、`TestCLIJSONLExprNoEntry`、`TestCLIJSONLExprSyntaxError`
   - 用法守卫：`TestCLIJSONLAstRejected`、`TestCLIJSONLUnquotedRejected`、`TestCLIJSONLUnquotedFalseAllowed`、`TestCLIJSONLUnquotedEnvRejected`、`TestCLIJSONLUnquotedFalseOverridesEnv`
   - 旧模式不变：`TestCLIOldModeASTAndExprFilePriority`

## 关于 plan acc-24 与用户任务原文的冲突（本轮重点核验）

plan 中 req-19/acc-24/todo-19/todo-22 与 constraints.policy 将「位置表达式与 -e/--expr-file 同时提供」写为「-e 优先、位置参数忽略」；而 turn6 用户任务原文与本次 Node 指派明确为「同时提供两种入口均报用法错误并退出 1」，并指示 **以用户任务原文为准**。核验结果：

- 实现（jp.go 守卫块）为「两者同时提供 → 报用法错误退出 1」，与用户任务原文一致；
- `TestCLIJSONLExprBothEntriesRejected` 断言退出码 1 且 stderr 含 `expr-file`，与实现一致；
- README「Expression entry」条目明确写「Providing both at the same time is a usage error」，与用户任务原文一致；
- 旧单文档模式下 `-e` 优先、位置参数忽略的行为仍由 `TestCLIOldModeASTAndExprFilePriority` 保留（与 plan acc-24 描述一致，但仅限旧模式）。

结论：实现、测试与 README 均按用户任务原文「同时提供→用法错误退出 1」落地；plan 的 acc-24 等文本仍为「-e 优先」旧表述，属计划文档与用户已修正需求不一致，本轮不据此判定实现违规（用户任务原文优先）。该计划文本不一致点已在此记录，供后续计划同步参考，不影响本轮 rule_review/unit_test 结论。

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`、`README.md`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对结果：

| 文件 | 状态 | 判定 |
| --- | --- | --- |
| jp.go | 修改 | 命中 allowed_paths `jp.go`，通过 |
| README.md | 修改 | 命中 allowed_paths `README.md`，通过 |
| jp_test.go | 修改（模块根） | 命中 allowed_paths `模块根目录新增 *_test.go`，通过 |
| go.mod / go.sum | 未改动 | 未触碰 forbidden_paths，通过 |
| test/ / scripts/ / .github/ / .ariadne/ / artifacts/ | 未改动 | 未触碰 forbidden_paths，通过 |

无任何变更落入 forbidden_paths。

## 任务规则核对（turn6：表达式入口 + 用法/表达式错误守卫 + README + 回归测试）

- 位置表达式与 -e/--expr-file 分别可用：`TestCLIJSONLExprFile`（`-e`）、`TestCLIJSONLExprFileLongFlag`（`--expr-file`）、`TestCLIJSONLStdin`（位置表达式，既有）均通过。
- 两者同时提供 → 用法错误退出 1：`TestCLIJSONLExprBothEntriesRejected` 通过，符合用户任务原文（非 plan acc-24 的 -e 优先）。
- -e 文件不存在 → 读取输入前报用法错误退出 1：`TestCLIJSONLExprFileMissing` 通过（共享逻辑在表达式解析阶段即读取 -e 文件并失败退出，先于任何输入读取）。
- 既无位置表达式也无 -e → 报用法错误退出 1：`TestCLIJSONLExprNoEntry` 通过。
- 表达式语法错误 → 读取输入前报错退出 1：`TestCLIJSONLExprSyntaxError`（CLI 级）通过，配合既有进程内 `TestRunJSONLCompilesExpressionBeforeReading`（readRecorder 断言未读输入）证明先编译后读取。
- --ast 与 --jsonl 组合 → 用法错误退出 1：`TestCLIJSONLAstRejected` 通过；旧模式 --ast 仍打印 AST 退出 0（`TestCLIOldModeASTAndExprFilePriority`）。
- 实际开启的 --unquoted 与 --jsonl 组合 → 用法错误退出 1：`TestCLIJSONLUnquotedRejected`（显式 --unquoted）与 `TestCLIJSONLUnquotedEnvRejected`（JP_UNQUOTED=true 无显式标志）均通过。
- --unquoted=false 不触发：`TestCLIJSONLUnquotedFalseAllowed` 与 `TestCLIJSONLUnquotedFalseOverridesEnv`（显式 false 覆盖 JP_UNQUOTED=true）均通过，输出为带引号紧凑 JSON。
- 旧单文档模式行为不变：`TestCLIOldModeASTAndExprFilePriority` 覆盖旧模式 --ast 打印 AST、-e 优先于位置参数；`TestCLIOldModeUnchanged` 覆盖旧模式基础输出与 --unquoted。旧模式显式传入 JSONL 专用选项仍退出 1（既有 `TestCLIOldModeRejectsJSONLOnlyFlags` 保留）。
- 保留既有能力：本轮未删除/弱化任何既有测试与失败断言，turn1~turn5 的 43 个测试全部保留，`--jsonl`/`--on-error=stop|skip`/`--max-record-bytes=N` 退出码契约（0/1/2/3）与旧单文档模式行为不变。
- 依赖：`go.mod` / `go.sum` 未改动，未引入新依赖。
- 参考别名表：`grep -rn alias_k jp.go jp_test.go README.md` 无结果，未使用参考别名表。
- 格式与静态检查：`gofmt -l jp.go jp_test.go` 无输出；`go vet ./...` 退出码 0。
- 政策：未生成 AB/CD TODO（用户未要求 AB/CD）。

## 结论

**passed** —— turn6 真实差异为 `jp.go`（runMain 顶部 --jsonl 用法守卫）、`README.md`（JSON Lines 章节）与 `jp_test.go`（runJPEnv/writeTempExprFile 辅助 + 12 个 CLI 级回归测试），全部命中 allowed_paths、未触碰 forbidden_paths，满足 req-19/req-20/req-21/req-22 任务规则；「两者同时提供表达式入口」按用户任务原文实现为「用法错误退出 1」（与 plan acc-24 旧表述不一致，已按用户任务原文优先核验为通过），未删除既有断言，既有 JSONL/--on-error/--max-record-bytes 与旧模式语义保留。
