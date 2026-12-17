# Rule review（本轮 CI 重新 review）

- review_snapshot: `ce9c93e218b3dc35f352f284381a7d333ae46ef460fdce09ae96ac72c40e27fb`
- review_snapshot_generated_at: `2026-12-05T18:50:12Z`
- baseline_snapshot: `60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- source_snapshot: `1199ba258412bfc3a45cd01824f811dd09f6734edbcf816219aa1a41bad5e5b7`
- test_snapshot: `3d457709c8e6978ba0f78b462a88064a4291c10684a020b44d66c6c376ea922e`

## 结论

无规则违规。当前候选（与实现阶段同一源码快照）的累计改动完全落在允许目录/文件内，未触碰任何禁止文件，未改动受保护配置，未发现越界或与本轮需求不一致的改动。

## 允许/禁止目录核验

允许修改：`jp.go`、新增 `*_test.go`、`test/cases/search.bats`、`README.md`。

实际改动（`git diff --name-only` + untracked）：

- 已修改（tracked）：`README.md`、`jp.go`、`test/cases/search.bats`
- 未跟踪新增（业务）：`jp_test.go`
- 未跟踪（生成/框架，非业务改动）：`coverage.out`、`artifacts/`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`

禁止路径检查（`git diff --name-only -- test/compliance test/vendor scripts .ariadne .github .trae .claude .codex go.mod go.sum Makefile`）为空，即：

- `test/compliance/**`、`test/vendor/**`、`scripts/**`、`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**` 均未改动。
- 受保护配置 `go.mod`、`go.sum`、`Makefile` 未改动。

## 逐需求一致性核验

| 需求 | 核验结果 |
| --- | --- |
| REQ-JSONL-01..08（--jsonl 开关/逐行读取/顺序紧凑输出含 null/空白行/CRLF/空输入/编译一次/流式即时输出） | `jp.go` runJSONL/processJSONL/evaluateJSONL 与 readRecord 实现一致；`evaluateJSONL` 每写一条即对实现 Flush() 的 writer 调用 Flush，满足 stdin 流式即时输出。 |
| REQ-JSONL-09..18（四类记录级错误、stop/skip、退出码 0/1/2/3） | `decodeLine` 区分坏 JSON/同一行多值/尾随垃圾，求值错误单列；`reportRecordError`+`jsonlExitCode` 分派退出码正确。 |
| REQ-JSONL-19..26（--max-record-bytes、原始字节长度、有界读取、CRLF 不计入、超长 stop/skip、非法 N 与旧模式显式传参退出 1） | `readRecord` 用 bufio.Reader 逐块有界累积（上限 maxRecordBytes+1），超长丢弃不整体入内存；`runJSONL` 校验取值；`runMain` 用 `c.IsSet` 拦截旧模式显式传 `--on-error`/`--max-record-bytes`。 |
| REQ-JSONL-27..31（两条真实子进程回归测试、工程约束、保留旧套件、如实报告覆盖率） | `jp_test.go` 的 buildJP 在 t.TempDir 构建二进制、context 超时保护、Cleanup 清理；测试一/二覆盖流式即时输出与 skip 超长恢复。 |
| REQ-JSONL-32..39（位置表达式/-e 入口、双入口/语法错误/--ast/--unquoted 组合退出 1、README） | `getExpression`+`runMain` 校验与 README `JSON Lines Mode (--jsonl)` 章节一致。 |
| REQ-JSONL-40..48（--query-alias 仅 --jsonl、三别名、互斥、未知别名退出 1、映射未完成、README） | `validQueryAliases` 固定三元素；`queryAliasExpression` 明确返回未找到（不猜测、不填占位），符合 REQ-JSONL-42/43 的“映射未完成、缺失依据”要求；README 已标注。 |
| REQ-JSONL-49（make build / make test 本地门禁） | 本轮由 unit_test 阶段真实执行并保存命令证据（见 unit-test/attempts/0006）。 |
| REQ-JSONL-50（CI compile→deploy jp-multi-test→functional jp-multi-functional） | 由本轮 compile/deploy/functional_test 平台阶段执行。 |

## 越界/占位核验

- `--query-alias` 三个别名的 JMESPath 映射未实现、未猜测、未填占位值，与计划一致（缺失依据：旧客户端查询别名表不可见）。
- 无删除/弱化失败断言：`test/compliance/**` 与 `test/vendor/**` 未改动，既有 bats/Go 用例保留。
