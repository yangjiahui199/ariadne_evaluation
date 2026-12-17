# rule_review 报告（attempt 0008）

- 阶段：rule_review
- 结论：passed
- 基线快照：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`
- 当前 review 快照：`1eae015be690abff47f6cc8e8d8221aaed89f132c11e1412179fa8ce62a209a1`
- 当前 source 快照：`26a91cb8973429fced9fbe55f4079e2538ff23f1ee94bb1ce33e571253652929`
- 当前 test 快照：`dce34c818b0ec10b4b29f28a6e261617858b6412f4f27f01f04c2bcb541fd1e4`
- 检查时间：2026-12-05T17:18:04Z

本轮为对最新 JP 候选（不新增需求、候选代码不变）的重新规则 review。快照 ID 与上一轮一致
（source/test/review 三者均未变化），证明候选源码、测试与工作区自上一轮以来未被改动。

## 1. 改动范围核验（允许目录 / 禁止文件）

`git status --short` 确认业务改动仅涉及允许文件：

- `jp.go`（修改）
- `jp_test.go`（新增，回归测试）
- `README.md`（修改）

禁止文件均未被修改：`go.mod`、`go.sum`、`test/vendor/**`、`test/compliance/**`、
`test/jp-compliance`、`scripts/**`、`.github/**`、`.ariadne/**`、`artifacts/**`（除 ci_test
自身产物目录外）。

review manifest 与 baseline.json 逐项比对：

- CHANGED：`README.md`、`jp.go`（仅这两个受控文件内容变化）
- ADDED：`jp_test.go`（允许的回归测试）、`coverage.out` 与 `jp`（测试/构建生成产物，非业务改动）
- REMOVED：无

`git diff --stat`（跟踪文件）：README.md +87；jp.go +446/-32。无越界变更、无新增需求外功能。

## 2. --query-alias 三别名映射逐字核验

取值依据仅限本会话第一条原始消息（turns.jsonl seq=1 的参考别名表）。逐字比对结果：

| 别名 | 第一条原始消息原文 | jp.go `queryAliases` 值 | 一致 |
| --- | --- | --- | --- |
| alias_k037 | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | ✅ |
| alias_k081 | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | ✅ |
| alias_k109 | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | ✅ |

`jp.go` 的 `queryAliases` map 仅含这三个别名（jp.go:29-33）。原参考别名表中其它 alias_kXXX
（如 alias_k001、alias_k038）未落地到代码、测试或文档。

## 3. --query-alias 行为核验

- 仅用于 `--jsonl`：未开启 `--jsonl` 且显式传入 `--query-alias` 时报
  `--query-alias is only valid with --jsonl` 并退出 1。
- 互斥：JSONL 模式下 `resolveExpression` 统计位置表达式 / `-e/--expr-file` / `--query-alias`
  三个入口数，>1 时报用法错误退出 1。
- 未知别名：`resolveQueryAlias` 对不在三别名集合内的取值报 `Unknown --query-alias` 并退出 1
  （jp.go:254-256）。
- 仅接受三别名：`queryAliases` map 仅三项；`TestRunMainQueryAliasUnknown` 覆盖原表非支持别名
  （alias_k001）与其它未知取值均退出 1。

## 4. README 文档核验

README.md 新增 `JSON Lines Mode (--jsonl)` 章节并含 `Query aliases (--query-alias)` 子章节
（README.md:135-189），覆盖：输入方式（stdin/-f/--filename；表达式经位置参数、-e/--expr-file 或
--query-alias 三选一）、流式输出、空白行、字节长度限制（--max-record-bytes=N）、stop/skip 策略
（--on-error）、退出码 0/1/2/3 语义，以及 --query-alias 用法（仅 --jsonl、仅三个别名、与位置
表达式及 -e/--expr-file 互斥、未知别名或无效组合退出 1）。

## 5. 既有能力与旧 CLI 行为保持不变

- JSONL 既有能力保留：--on-error=stop|skip、--max-record-bytes=N、表达式入口（位置表达式与
  -e/--expr-file）、--ast/实际开启 --unquoted 模式守卫、流式输出、空白行/物理行号、退出码 0/1/2/3。
- 旧模式（非 --jsonl）保留：`runLegacy` 单文档路径、-c/-u/--ast/-e 语义、-e 优先于位置表达式。
- 真实子进程集成测试保留：`TestJPSubprocessStreamsFirstRecord`、`TestJPSubprocessSkipOversizeRecovery`。

## 6. 结论

未发现越界变更、未发现禁止文件改动、未发现需求相关缺陷。三个别名映射与第一条原始消息逐字一致；
--query-alias 仅用于 --jsonl 且与位置表达式及 -e/--expr-file 互斥，未知别名或无效组合退出 1，
仅接受三个别名；README 已说明用法、三个别名、互斥与退出码语义；既有 JSONL 能力与旧 CLI 行为及
退出码 0/1/2/3 语义保持不变。候选代码自上一轮未改动。rule_review 通过。
