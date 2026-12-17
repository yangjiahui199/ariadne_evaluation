# rule_review 报告（attempts/0006）

## 范围与基线

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id `jp-jsonl-basics`，覆盖 req-1~req-22）
- 共享范围：`artifacts/dev-flow/worktree/scope.json`
  - review：业务根 `.`，排除 `artifacts` / `build` / `jp`
  - source：`jp.go`、`go.mod`、`go.sum`
  - test：`test/`、`jp_test.go`
- 基线（改动前 review 快照）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（entry_count=110，generated_at 2026-12-05T12:11:55Z）
- 本轮（turn7）用 `dev_sim snapshot`（CLI 0.2.9）对当前工作区重新计算三组快照，结果与 turn6 逐字节一致：
  - source_snapshot：`5c276efdb31176513c1ca7f14daca6c69fecdad2ea5016d04e7f4e277b1f74b5`（entry_count=3）
  - test_snapshot：`c27a087e60e8fc9a60e5751f297142cae6936b6cb65f22c40777d418120ee2be`（entry_count=25）
  - review_snapshot：`bce9b0082a4d3883d51125f3e4b4f95ead233641a7aa8df9ccdd6a23df5910c4`（entry_count=111）
  - 生成时间：2026-12-05T15:27:55Z（三组同一时刻计算）

三组快照与 turn6 完全一致 ⇒ 本轮为纯核验轮，**无任何增量业务代码/测试改动**。`coverage.out` 已保存到 `artifacts/`（排除区）并从业务根移除，未污染 review 范围。

## 完整业务改动范围核验

`git status --short` 与 `git diff --name-only`（tracked）确认：

- tracked 修改：`README.md`、`jp.go`（`git diff` 仅这两项）
- 未跟踪新增：`jp_test.go`（模块根，命中 allowed_paths「模块根目录新增 *_test.go」）
- 其余未跟踪项为框架/产物脚手架（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`），非业务代码，且 `artifacts/` 属于 review 排除区。

**业务改动范围 = `jp.go` + `jp_test.go` + `README.md`，与计划 allowed_paths 完全一致，未触碰任何 forbidden_paths。**

## 累计 JSONL 需求与实现一致性逐项核验

| 需求 | 实现位置 | 核验结论 |
| --- | --- | --- |
| req-1/req-11 JSONL 输入源 stdin/-f | jp.go runJSONL 的 in 选择（os.Stdin / os.Open） | 一致，`TestCLIJSONLStdin`/`TestCLIJSONLFile`/`TestCLIJSONLFileMissing` 通过 |
| req-2 逐行紧凑 JSON 输出（含 null） | runJSONL json.Marshal + null 字面量 | 一致 |
| req-3/req-14 空白行跳过计入物理行号、先查长度 | runJSONL 循环 lineNo++/TrimSpace 前先判 overlong | 一致 |
| req-4 行尾兼容 | readLine 去 LF/CRLF | 一致 |
| req-5 空输入退出 0 | runJSONL 循环 EOF 即 break | 一致 |
| req-6 表达式编译一次 + 流式 | runJSONL 顶部 Compile 一次；逐行 Write | 一致 |
| req-7 记录错误 + 物理行号 | decodeJSONLDocument + 各类 stderr 带 line N | 一致 |
| req-8 旧模式不变 + 回归测试 | runMain 旧路径保留；55 个 Go 测试全保留 | 一致 |
| req-9~req-11 --on-error=stop\|skip | runMain onError 校验 + runJSONL 分支 | 一致 |
| req-12 流读写错误退出 3 | runJSONL 读/写错误 return 3 | 一致 |
| req-13~req-14 --max-record-bytes 校验/按字节计 | parseMaxRecordBytes + readLine 字节计数 | 一致 |
| req-15/req-16 stop/skip 超长处理 | runJSONL overlong 分支 + drainLine 有界丢弃 | 一致 |
| req-17 旧模式显式传 JSONL 专用选项报用法错误 | runMain `c.IsSet("on-error"/"max-record-bytes")` | 一致 |
| req-18 真实子进程流式 + skip 超长恢复 | TestCLIJSONLSubprocessStreamsBeforeEOF/TestCLIJSONLSubprocessSkipOverlongRecovers | 一致，测试通过 |
| req-19 表达式入口（位置/-e） | runMain 共享逻辑 | 一致 |
| req-20 用法/表达式守卫（--ast/实际开启 --unquoted/两入口） | runMain 顶部 `if c.Bool("jsonl")` 守卫块 | 一致，`--unquoted=false` 不触发 |
| req-21 README 文档 | README「JSON Lines (--jsonl) Mode」+ Exit codes 表 | 一致 |
| req-22 回归测试 | jp_test.go 12 个 CLI 级 + 既有 43 个 | 一致 |

## 用法守卫一致性（req-20 + 表达式入口）

用 `/tmp/jp_verify`（`go build` 产物）实测：

- `--jsonl --ast foo` → 退出 1，stderr `--ast cannot be used with --jsonl` ✓
- `--jsonl --unquoted foo` → 退出 1 ✓
- `--jsonl --unquoted=false foo` → 退出 0，输出 `"bar"` ✓（不触发守卫）
- `JP_UNQUOTED=true --jsonl foo` → 退出 1 ✓（环境变量实际开启）
- `JP_UNQUOTED=true --jsonl --unquoted=false foo` → 退出 0 ✓（显式 false 覆盖环境变量）
- `--jsonl -e <file> foo`（两入口同时提供）→ 退出 1 ✓（按用户任务原文「同时提供→用法错误退出 1」）
- `--jsonl -e /nonexistent` → 退出 1 ✓；`--jsonl`（无入口）→ 退出 1 ✓

## 旧单文档模式行为核验

- `jp foo` → `"bar"` 退出 0 ✓
- `jp -u foo` → `bar` 退出 0 ✓
- `jp --ast foo` → 打印 AST 退出 0 ✓
- `jp --unquoted=false foo` → `"bar"` 退出 0 ✓
- `jp -e <file> foo` → `-e` 优先（`TestCLIOldModeASTAndExprFilePriority`）✓
- `jp --on-error=stop foo`（无 --jsonl）→ 退出 1（JSONL 专用选项守卫）✓

以上均与基线行为一致，旧单文档模式未受影响。

## 观察项（非回归，非范围外新增）

`main()` 中 `app.Run(os.Args)` 被改为 `if err := app.Run(os.Args); err != nil { os.Exit(1) }`（引入于 turn4/attempts 0003）。经读 urfave/cli v1.22.5 `app.go` 源码确认，`App.Run` 仅在不进入 Action 的 CLI 解析错误路径（未知 flag、缺 flag 值、normalizeFlags 错误、required flag 缺失）返回非 nil；原代码忽略该返回值导致此类**非法 CLI 调用**退出 0，现改为退出 1。该改动只影响「非法用法」这一错误路径，**不改变任何合法旧单文档模式调用**，且与 README 退出码表「1=用法错误」契约一致；有效旧模式调用行为不变。据此判定不构成旧模式回归。

## 目录与文件规则

计划 `constraints`：

- allowed_paths：`jp.go`、`test/cases/search.bats`、`模块根目录新增 *_test.go`、`README.md`
- forbidden_paths：`test/vendor/**`、`test/compliance/**`、`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`、`go.mod`、`go.sum`

核对结果（`git diff --name-only` + `git status --short`）：

| 文件 | 状态 | 判定 |
| --- | --- | --- |
| jp.go | 修改 | 命中 allowed_paths `jp.go`，通过 |
| README.md | 修改 | 命中 allowed_paths `README.md`，通过 |
| jp_test.go | 新增（模块根） | 命中 allowed_paths `模块根目录新增 *_test.go`，通过 |
| go.mod / go.sum | 未改动 | 未触碰 forbidden_paths，通过 |
| test/ / scripts/ / .github/ | 未改动 | 未触碰 forbidden_paths，通过 |

无任何业务代码变更落入 forbidden_paths。

## 格式与静态检查

- `gofmt -l jp.go jp_test.go` 无输出（退出码 0）
- `go vet ./...` 退出码 0

## 结论

**passed** —— 本轮为纯核验轮，无增量代码改动（三组快照与 turn6 逐字节一致）。累计 JSONL 需求（req-1~req-22）与 jp.go/jp_test.go/README.md 真实实现一致；完整业务改动范围仅限 `jp.go`/`jp_test.go`/`README.md`，未触碰 forbidden_paths；旧单文档模式行为保持不变；「同时提供两种入口→用法错误退出 1」按用户任务原文核验通过。
