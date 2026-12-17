# implement turn 6 记录（repeat-2）

## 目标

完善 `--jsonl` 的表达式入口与组合校验：

1. 位置表达式与 `-e/--expr-file` 分别可用。
2. 同时提供两种入口、表达式语法错误、`--ast` 或实际开启的 `--unquoted` 与 `--jsonl` 组合均报用法错误并退出 1。
3. `--unquoted=false` 不算开启，旧 CLI 行为保持不变。
4. 更新 README（输入方式、流式输出、空白行、字节长度限制、stop/skip、退出码）。
5. 补充对应测试；本地 review + UT + 覆盖率（不设阈值）。

## 实现

### jp.go（runMain）

- 引入局部变量 `jsonl := c.Bool("jsonl")`，避免重复取标志。
- 在 `--jsonl` 分支内新增三组校验（均在解析表达式之前）：
  - `c.String("expr-file") != "" && len(c.Args()) > 0` → `Error: --expr-file and a positional expression cannot be used together.`（退出 1，不读取输入）。
  - `c.Bool("ast")` 为真 → `Error: --ast cannot be used together with --jsonl.`（退出 1）。
  - `c.Bool("unquoted")` 为真（有效值，含 `-u`/`--unquoted=true`/`JP_UNQUOTED=true`）→ `Error: --unquoted cannot be used together with --jsonl.`（退出 1）。
  - `--unquoted=false` 使 `c.Bool("unquoted")` 返回 false，不触发组合错误。
- 表达式语法错误由既有 `runJSONL` 在 `jmespath.Compile` 阶段（读取任何输入行之前）报错返回 1；`-e/--expr-file` 读取失败由既有 `ioutil.ReadFile` 错误路径返回 1。
- 旧模式（无 `--jsonl`）的 `--ast`/`--unquoted`/入口行为保持不变。

### README.md

新增 “JSON Lines (--jsonl) Mode” 章节，覆盖：
- 表达式输入方式（位置表达式与 `-e/--expr-file`）、两者互斥。
- 输入来源（stdin 与 `-f/--filename`）。
- 流式输出（逐条立即输出、保持输入顺序、恒为带引号紧凑 JSON）。
- `--ast`/启用 `--unquoted` 与 `--jsonl` 冲突、`--unquoted=false` 不触发。
- 空白行跳过但计入物理行号；LF/CRLF/末行无换行。
- `--max-record-bytes`（默认 1048576，范围 1..67108864）。
- `--on-error=stop|skip`（默认 stop）。
- 退出码矩阵 0/1/2/3。

### jp_test.go

新增测试：
- `TestCLIJSONLExprFile`：`--jsonl -e <exprfile>` 从文件读取表达式（stdin 输入）。
- `TestCLIJSONLExprFileWithFilenameInput`：`--jsonl -e <exprfile> -f <input>`。
- `TestCLIJSONLExprFileAndPositionalConflict`：两者同时提供退出 1、无输出。
- `TestCLIJSONLExprFileBadExpression`：expr-file 语法错误退出 1、无输出。
- `TestCLIJSONLAstConflict`：`--jsonl --ast` 与 `--ast --jsonl` 均退出 1。
- `TestCLIJSONLUnquotedConflict`：`--unquoted`/`-u`/`--unquoted=true` 与 `--jsonl` 均退出 1。
- `TestCLIJSONLUnquotedEnvConflict`：`JP_UNQUOTED=true` 环境变量下 `--jsonl` 退出 1。
- `TestCLIJSONLUnquotedFalseAllowed`：`--jsonl --unquoted=false` 退出 0、正常输出。
- `TestCLIOldModeUnquotedFalse`：旧模式 `--unquoted=false` 保持带引号输出。

## 验证

- `gofmt -l jp.go jp_test.go`：无输出（格式正确）。
- `go vet ./...`：无告警。
- `go test ./...`：`ok github.com/jmespath/jp`（63 个测试全部通过）。
- `go test -coverprofile=coverage.out ./...`：`coverage: 37.5% of statements`。
- `go tool cover -func=coverage.out`：processJSONL 95.2%、readRecordLine 82.1%；main/runMainAndExit/errMsg/runMain/runJSONL 由 CLI 子进程 exec 测试覆盖，不计入 profile。

## 快照（dev_sim snapshot）

- source（jp.go + README.md）：`003b1760b0abc35e86462cffc418e9035e70c29f00f9d97e12309a87135e787e`
- test（jp_test.go）：`14909d10f301c54df1c7765944816ff3e3d76999a418d3598a0cae394bb58ab1`
- review（`.`，排除 artifacts/coverage.out）：`aef9805393d2ced9e6425cb9b4db44091bf3c55105595be29974e821aaee288f`
- 时间：`2026-11-27T21:02:16Z`

## 结论

四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）全部通过，实现进度为“已实现，待 CI 验证”。本轮不执行 CI 编译/部署/功能测试与 AB/CD。
