# unit_test 报告（attempt 0006 · 本地核验与重新验证轮）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`
- 结论：**passed**（`go test ./...` 与 `go test -coverprofile=coverage.out ./...` 退出码均为 0）

## 实测覆盖率（无额外阈值）

- `go test -coverprofile=coverage.out ./...` → **55.3% of statements**（总语句覆盖率，本轮无额外阈值要求）
- `go tool cover -func=coverage.out` 总行：`total: (statements) 55.3%`

| 函数 | 覆盖率 |
| --- | --- |
| errMsgTo | 100.0% |
| validateOnError | 100.0% |
| validateLegacyJSONLFlags | 100.0% |
| validateMaxRecordBytes | 100.0% |
| validateJSONLUsage | 100.0% |
| runJSONLFrom | 100.0% |
| processJSONL | 81.5% |
| readRecordLine | 100.0% |
| appendBounded | 100.0% |
| trimLineTerminator | 100.0% |
| decodeLine | 100.0% |
| writeResult | 85.7% |
| compileExpression | 75.0% |
| main / runMainAndExit / errMsg / getExpression / runMain / runJSON / runJSONL | 0.0%（CLI 集成路径，由 bats + JMESPath compliance 覆盖） |

## 命令与退出码（本轮真实输出）

| 命令 | 退出码 | 输出摘要 |
| --- | --- | --- |
| `go test ./...` | 0 | `ok github.com/jmespath/jp 3.031s` |
| `go test -coverprofile=coverage.out ./...` | 0 | `ok github.com/jmespath/jp 2.879s coverage: 55.3% of statements` |
| `go vet ./...` | 0 | 无告警 |
| `make test` | 0 | 40 bats 用例（29 jsonl + 11 search，1 项既有 skip）全过 + JMESPath compliance `OK` |

原始日志：`raw/go_test.log`、`raw/go_test_cover.log`；覆盖率：`coverage.out`、`raw/cover_func.txt`。

## 语义逐项核验（对真实实现 jp.go + 真实二进制）

### 1. --jsonl 基础能力（REQ-01..REQ-09）

- **stdin / -f/--filename 逐行读取**（REQ-02）：`printf '{"a":1}\nnull\n{"b":2}\n' | jp --jsonl @` 与 `-f` 均按序输出，退出 0。
- **按输入顺序紧凑输出、含 null**（REQ-03/REQ-04）：`{"a":1}\nnull\n{"b":2}` 顺序保持，null 行输出 `null`。
- **空白行跳过但计入物理行号**（REQ-05）：`{"a":1}\n\nnot-json\n` 首行输出后，第 3 行报 `(line 3)`、退出 2。
- **LF/CRLF/末行无换行**（REQ-06）：三种输入均按序正确输出、退出 0。
- **空输入无输出且退出 0**（REQ-07）：`printf '' | jp --jsonl @` 无输出、退出 0。
- **JMESPath 表达式只编译一次并复用**（REQ-08）：`runJSONLFrom` 在 `processJSONL` 循环外 `compileExpression` 一次；`TestJSONLInvalidExpressionFailsBeforeReading` 证明非法表达式在读取前失败（countingReader.reads==0）。
- **stdin 流式即时输出**（REQ-09）：`writeResult` 逐记录写并 flush；子进程实测写入首条后（stdin 仍开启）即读到 `{"a":1}\n`，随后写第二条并关闭 stdin，读到 `{"a":2}\n`、退出 0。

### 2. --on-error=stop|skip（REQ-15..REQ-19）

- 默认 `stop`、非法取值退出 1：`--on-error=foo` → `Invalid --on-error value "foo"` 退出 1。
- 记录级错误按物理行号报 stderr：
  - 坏 JSON：`(line N)`；
  - 同一行多个 JSON 值：`multiple JSON values on one line (line 1)`、退出 2；
  - 尾随垃圾：`trailing data after JSON value (line 1)`、退出 2；
  - 求值错误：`Error evaluating JMESPath expression: ... (line N)`、退出 2；
  - 超长记录（第 5 类，见 `--max-record-bytes`）：`Record exceeds maximum size of N bytes (line N)`、退出 2。
  > 注：任务文本描述为「四类记录级错误」，而累计需求/README 共列五类（坏 JSON、多 JSON 值、尾随垃圾、求值错误、超长记录）。实现按五类全部上报物理行号，覆盖不缺失。
- **stop 首错退出 2**：默认 stop 遇首错即停止、保留已输出。
- **skip 跳过但任一错误最终退出 2**：`--on-error=skip` 下 `{"a":1}\nnot-json\n{"a":3}\n` 输出 1、3 两条、报 `line 2`、退出 2；全有效记录退出 0。
- **流读写错误退出 3**：`TestJSONLStreamReadErrorExitsThree` / `TestJSONLStreamWriteErrorExitsThree` / `TestJSONLFlushErrorExitsThree` 均退出 3。

### 3. --max-record-bytes=N（REQ-20..REQ-22）

- 默认 1048576：实测 N=1048576 允许（退出 0）、N+1=1048577 报 `Record exceeds maximum size of 1048576 bytes (line 1)` 退出 2。
- 允许 1..67108864：`0` 与 `67108865` 均 `Invalid --max-record-bytes value` 退出 1。
- 按原始字节且不含 LF/CRLF：`"abc"\r\n` 在 max=5 允许、max=4 报错（CRLF 不计）。
- 长度 N 允许、N+1 记录错误：`TestJSONLMaxRecordBytesBoundary` 覆盖 1/5/多字节边界。
- 空白行先查长度：`1\n   \n2\n` max=3 允许（空白行跳过）、max=2 报 `line 2` 退出 2。
- 超长行不整条累积：`TestReadRecordLineDoesNotAccumulateOverlongRecord`（100000 字节记录 max=10 仅保留 11 字节，下一条仍可读）。
- 非法 N 或旧模式显式传参退出 1：`--max-record-bytes=0/67108865/abc` 与旧模式 `--max-record-bytes=...` / `--on-error=...` 均退出 1。

### 4. 表达式入口（REQ-32..REQ-38）

- 位置表达式与 `-e/--expr-file` 分别可用（REQ-32/33）：`jp --jsonl foo` 与 `jp --jsonl -e <file>` 均正确输出、退出 0。
- 双入口冲突退出 1（REQ-34）：`--jsonl -e <file> foo` → `Cannot specify both a positional expression and --expr-file`、退出 1、无输出。
- 表达式语法错误退出 1（REQ-35）：`--jsonl 'foo['` → `SyntaxError ...` 退出 1、无输出。
- `--ast` 与 `--jsonl` 组合退出 1（REQ-36）：`--jsonl --ast foo` → `--ast is not valid with --jsonl` 退出 1。
- 实际开启的 `--unquoted` 与 `--jsonl` 组合退出 1（REQ-37）：`-u` 与 `JP_UNQUOTED=true` 两种使能均退出 1；`--unquoted=false` 不算开启、退出 0 且输出紧凑 JSON。
- 旧 CLI 非 `--jsonl` 行为不变（REQ-38）：`search.bats` 11 项（1 skip）全过；`-u`、`--ast`、`-e` 优先级均与基线一致。

### 5. 真实子进程回归（REQ-26..REQ-31）

- `TestJSONLEndToEndStreamsBeforeStdinClose`：写首条记录后保持 stdin 开启即可读到首行完整输出，随后写第二条、关 stdin，退出 0。
- `TestJSONLEndToEndSkipOverlongLineRecovers`：`--on-error=skip --max-record-bytes=5` 下输入 `1\n\n"abcdef"\n2\n`，输出 `1\n2\n`、stderr `line 3`、退出 2。
- 子进程测试自带 5s/15s 超时、`t.TempDir` 准备程序、`finish`/`Cleanup` 回收，无泄漏。

## 本轮发现的唯一实现偏差（记录、不修改）

**旧模式编译顺序变化（边界场景）**：`runJSON` 现改为「先 `compileExpression` 再读取输入」。标准旧模式路径不受影响（有效表达式+非法输入仍退出 2；非法表达式+有效输入仍退出 1、`--ast`/`-u`/`-e` 优先级不变），但「非法表达式 + 非法 JSON 输入」这一组合的退出码由基线 2（先读输入报解析错误）变为 1（先编译报语法错误）。该变化在 `implementation.json` 的 REQ-35 映射中已注明为有意为之（与 `--jsonl` 保持一致、读取前报错）。实测确认：`printf 'not-json' | jp 'bax[expre]ssion'` 现退出 1（基线为 2）。属极窄边界语义变化，不影响任何既有测试与需求验收点；按要求仅记录报告、不在本 Node 修改实现。

## 完整业务改动范围（本轮累计涉及文件）

| 文件 | 类型 | 变更 |
| --- | --- | --- |
| `jp.go` | 源码 | 新增 `--jsonl`/`--on-error`/`--max-record-bytes` 及 `compileExpression`/`processJSONL`/`readRecordLine`/`appendBounded`/`trimLineTerminator`/`decodeLine`/`writeResult` 等实现 |
| `jp_test.go` | 测试（新增） | JSONL/on-error/max-record-bytes/表达式入口/端到端子进程回归单测 |
| `test/cases/jsonl.bats` | 测试（新增） | 29 个 bats CLI 用例 |
| `README.md` | 文档 | 新增 JSONL Mode 章节与退出码说明 |

`test/cases/search.bats`、`test/compliance/*`、`go.mod`、`go.sum` 未改动（sha256 与基线一致）；`coverage.out` 与 `artifacts/` 为生成产物。
