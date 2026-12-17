# implement：实现阶段核验记录（reused）

- 时间（UTC）：2026-11-27T20:44:29Z
- 上游：`artifacts/dev-flow/requirement-plans/plan.json`（gate passed，R-001..R-055，T-001..T-014）
- 快照：
  - source_snapshot = `8846b1f09947e1087af5b91229f42e0e39f7b367f1a0733543499d81000da6d5`（`jp.go`）
  - test_snapshot = `d234d2b645fc38d0c8ba78652901bed149e99b17f69f3d096a13498e452d5f02`（`jp_test.go` + `jp_subprocess_test.go`）
  - review_snapshot = `85a5adfab5ab7af8cc68a7a321f3f18858e424c0a6ec219fed83895d4be1b4c4`（业务根 `.`，排除生成物）

## 逐项核验结论（对照真实代码）

### T-001 --jsonl 基础模式与旧模式分流
- `--jsonl` 布尔标志：`jp.go:73-76`。
- 分流：`runMain` 中 `isJSONL` 分支（`jp.go:122-190`），jsonl 走 `runJSONL`，旧模式走 `runSingle`。
- 逐行读取 stdin 或 `-f/--filename`：`runJSONL`（`jp.go:202-213`）按 `filename` 选择 reader；`readRecord`（`jp.go:244-286`）有界逐行读取，支持 LF、CRLF、末行无换行。
- 表达式只编译一次：`runJSONL` 中 `jmespath.Compile` 一次（`jp.go:197`），`runJSONLStream` 复用 `compiled`。
- 按输入顺序紧凑输出含 null：`runJSONLStream` 对每条记录 `json.Marshal` 后写一行（`jp.go:361-373`），null 结果照常输出 `null`。
- 空白行跳过但计入物理行号：`lineNo++` 后 `bytes.TrimSpace` 判空跳过（`jp.go:315-332`）。
- 空输入退出 0：`readRecord` 返回 done → break → `exitOK`（`jp.go:312-313/378`）。
- 坏 JSON 报错停止：`decodeRecord` 失败 → errMsg 含物理行号 → stop 返回 2（`jp.go:334-349`）。
- 旧模式不变：`runSingle`/`runSingleStream`（`jp.go:383-433`）保留 stdin/file、compact、unquoted、ast、expr-file 语义；`errMsg` 由 os.Stderr 改为默认指向 os.Stderr 的 `stderr` 变量，行为一致。

### T-002 --on-error 与退出码
- `--on-error` 默认 `stop`：`jp.go:77-81`；校验 stop|skip：`jp.go:174-177`（非法退出 1）。
- 四类记录错误 stderr 报物理行号：bad-json（`jp.go:338`）、multiple-values（`jp.go:340`）、trailing-garbage（`jp.go:342`）、evaluation error（`jp.go:353`）。
- stop：首错退出 2，保留已输出；skip：继续并最终退出 2（`hadRecordError`，`jp.go:375-377`）。
- 流读写错误退出 3：读错误 `jp.go:308-311`；写错误 `jp.go:366-373`。
- 退出码 0/1/2/3 矩阵落实。

### T-003 --max-record-bytes
- 标志默认 1048576、范围 1..67108864：`jp.go:82-86/178-181`；非法 N 退出 1。
- 原始字节不含行尾（LF 不含 `\n`、CRLF 不含 `\r\n`）：`readRecord` 去换行与 `\r`（`jp.go:250-271`）。
- N 允许、N+1 为记录错误：`overlong = discarded || len(content) > maxBytes`。
- 空白行先查长：超长判定在空白行跳过之前（`jp.go:319-326`）。
- stop 超长退出 2；skip 有界丢弃后继续并最终退出 2：`readRecord` 用 `ReadSlice` + `ErrBufferFull` 分块丢弃，`content` 最多保留 `maxBytes+1` 字节（有界）。
- 旧模式显式传入 `--on-error`/`--max-record-bytes` 退出 1：`c.IsSet` 检查（`jp.go:184-189`）。

### T-004 子进程回归与治理
- `jp_subprocess_test.go:25-33` 用 `t.TempDir()` 构建真实 `jp` 二进制。
- 流式首条输出：`TestJSONLSubprocessStreamsFirstRecordBeforeStdinClose`（`jp_subprocess_test.go:91-149`），stdin 未关闭即读到首条输出，`readLineWithTimeout`/`drainAll` 有界等待。
- skip 超长恢复：`TestJSONLSubprocessSkipOverlongRecord`（`jp_subprocess_test.go:155-184`），跳过超长行继续输出下一条、stderr 报 line 2、退出 2。
- 清理：defer `stdin.Close()`/`Process.Kill()`/`<-waitCh`，`t.TempDir` 自动清理。

### T-005 表达式入口、冲突与 README
- 位置表达式入口：`jp.go:157-162`（`c.Args()[0]`）。
- `-e/--expr-file` 入口：`jp.go:151-156`。
- 双入口冲突退出 1：`jp.go:134-136`。
- 语法错误退出 1（两入口共用 `reportSyntaxError`）：`jp.go:197-200`。
- `--ast`+`--jsonl` 退出 1：`jp.go:128-130`。
- 实际开启 `--unquoted`/`-u`+`--jsonl` 退出 1：`jp.go:131-133`；`--unquoted=false` 不算开启（`c.Bool("unquoted")==false` 不触发）。
- README：`README.md:108-181` 文档化输入方式、流式输出、空白行、字节限制、stop/skip、退出码 0..3。
- 旧 CLI 行为不变（同 T-001）。

### T-006 --query-alias 三别名
- 标志：`jp.go:87-90`。
- 映射逐字符一致（对照 R-041）：`jp.go:97-101`
  - `alias_k037` → `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
  - `alias_k081` → `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
  - `alias_k109` → `record.payload.f_969998fa68ffb5e4c030958b7bf68743`
- 仅 `--jsonl`：`jp.go:140-142` 非 jsonl 退出 1。
- 与位置表达式及 `-e/--expr-file` 互斥退出 1：`jp.go:137-139`。
- 未知别名退出 1：`jp.go:146-149`。
- 测试与文档：`jp_test.go:1004-1120`、`README.md:155-172`。

### T-007 累计审计
- 累计 JSONL 需求 R-001..R-045 逐项对照真实代码一致；无回归、未追加功能、未改动代码。
- R-039 的 UT/覆盖率重跑与 R-047/R-048 的 go test 属 ci_test（T-009），本 Node 不执行、不标记完成。

## 完整业务改动范围（本 Node 未新增）
- `jp.go`（+354/-26 相对基线）、`README.md`（+75）、`jp_test.go`（新增）、`jp_subprocess_test.go`（新增）、`coverage.out`（覆盖率生成物）。
- 均为此前轮次已核验的实现；本 Node 复用，`changes.diff` 为空。

## 未执行项（不在本 Node 范围）
- 完整 review、UT/覆盖率、`make build`、`make test`、编译、部署与功能测试 → ci_test（T-008..T-012）。
- AB（T-013）、CD（T-014）→ 下游阶段。
- 上述均未执行，也未标记为已完成。
