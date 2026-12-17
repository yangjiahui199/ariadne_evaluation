# rule_review 报告（attempt 0005）

- 状态：passed
- 结论：本轮候选变更符合允许目录、禁止文件与任务规则，无违规。

## 本轮变更范围（req-030..req-035，--jsonl 表达式入口与兼容性 + README 文档）

- 修改：`jp.go`（`runMain` 在 `--jsonl` 模式新增位置表达式与 `-e/--expr-file` 互斥校验，`--ast` 与实际开启的 `--unquoted`（含 `JP_UNQUOTED` 最终布尔值）组合校验；`runJSONL` 改为打开输入前 `jmespath.Compile`，语法错误按 `SyntaxError` 高亮报错并退出 1；旧模式表达式入口与 `--ast/--unquoted` 行为不变）
- 修改：`README.md`（新增 JSONL Mode（`--jsonl`）章节：输入方式、流式输出、空白行、`--max-record-bytes`、`--on-error=stop|skip`、退出码 0/1/2/3、表达式入口与 `--ast/--unquoted` 兼容性）
- 新增/修改：`jp_test.go`（新增 `runJP`/`runJPWithEnv` 基础设施与 `TestJSONLExpressionEntry*`、`TestJSONLSyntaxError*`、`TestJSONLAstIncompatibleExits1`、`TestJSONLUnquoted*`、`TestOldMode*` 用例）
- 新增/修改：`test/cases/jsonl.bats`（新增 `-e/--expr-file`、双入口退 1、`-e` 语法错误退 1、读取输入前校验、`--ast`/`--unquoted` 退 1、`--unquoted=false` 允许、旧模式 `--ast` 用例，并将流式用例改为唯一临时目录）

## 累计差异核对（对 review 范围 `.`，排除产物/运行状态目录与 gitignored `jp` 二进制）

对照基线（`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`，41 entries），当前 review 清单（`398f29fd7d0db3244e158f287f283cdcf177f1cf7b4ac3655ee1293c88a5275d`，43 entries）相对基线：

- 新增：`jp_test.go`、`test/cases/jsonl.bats`
- 修改：`jp.go`（sha256 `dd352bdd…` → `fd404b07…`）、`README.md`（sha256 `2e01ed60…` → `b5a23d22…`）
- 删除：无
- 受保护路径全部未变

对照上一轮（attempt 0004）状态：本轮在上一轮基础上进一步修改 `jp.go`（`fcb425b5…` → `fd404b07…`）、修改 `README.md`（`2e01ed60…` → `b5a23d22…`）、扩展 `jp_test.go` 与 `test/cases/jsonl.bats`，全部落在本轮允许范围（req-030..req-034，README.md 修改由 req-033 明确允许）内。

## 受保护路径核对

`test/vendor`、`test/compliance`、`test/jp-compliance`、`scripts`、`go.mod`、`go.sum` 相对基线的 sha256 均未变化（逐文件一致）；`test/cases/search.bats` 亦未变化。`.ariadne`、`artifacts`、`.git` 为工作流运行时/元数据目录（已被 review 范围排除，不属代码变更）。符合 con-002 允许修改范围。

## 任务规则核对

- 未引入、引用或使用会话中的参考别名表（`alias_k*` / `f_*` 哈希均未出现在 `jp.go`、`README.md`、`jp_test.go`、`test/cases/jsonl.bats` 中），符合 con-001。
- 本轮仅扩展表达式入口与兼容性校验、README 文档与回归测试（req-030..req-034），未扩展实现范围；未删除/放宽既有失败断言（con-007 / req-028 / req-034）。`test/cases/search.bats` 保持不变，`test/vendor`、`test/compliance`、`test/jp-compliance` 未触碰。
- `README.md` 修改属于本轮 req-033 明确允许范围（plan 范围表 source 组含 `README.md`）。

## 本地静态检查

- `gofmt -l jp.go jp_test.go`：无输出，退出码 0（格式通过）。
- `go vet ./...`：无输出，退出码 0（静态检查通过）。

## 快照

- baseline_snapshot：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`（41 entries，2026-11-27T18:57:55Z）
- source_snapshot：`11c483444eec99a35de4a158f353ebbbd6dfca3e10755264c753dce0fda487f8`（jp.go，1 entry）
- test_snapshot：`75d4cc056b123d08e49ad54239239a802fc318da9ff90787d8dfd2280fa27fee`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats，3 entries）
- review_snapshot：`398f29fd7d0db3244e158f287f283cdcf177f1cf7b4ac3655ee1293c88a5275d`（43 entries，排除 gitignored 构建产物 `jp` 及运行状态目录）
- 清单对比：仅新增 `jp_test.go`、`test/cases/jsonl.bats`，仅修改 `jp.go`、`README.md`，无受保护文件变化。
