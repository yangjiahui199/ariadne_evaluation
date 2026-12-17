# rule_review report (attempt 0003)

## Verdict
passed

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 业务改动仅 jp.go（改）、jsonl.go（新增）、jsonl_test.go（新增）；test/vendor、.git、go.mod、go.sum 等受保护路径均未改动（`git status --short -- test/ go.mod go.sum` 为空；`git diff --name-only` 仅 jp.go）。 |
| 任务规则（本轮范围） | 通过 | 本轮只实现 --jsonl 上的 --max-record-bytes=N（默认 1048576，1..67108864）；代码 grep `alias_k` / `alias` 无参考别名表内容，未使用、未引用、未复制别名表。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[jp.go]（104 个文件未变）。 |
| gofmt / go vet | 通过 | `gofmt -l jp.go jsonl.go jsonl_test.go` 空输出；`go vet ./...` 通过。 |

## 快照
- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d (entry_count=105)
- review_snapshot: 05cacd1333141a775599dc78c7a275b1ebcf149c69471f8809b885695df7fe25 (entry_count=107)
- 结论：无违规，无越界修改；新增 2 个文件（jsonl.go / jsonl_test.go）与修改 1 个文件（jp.go）均在 editable_scope 内。

## 代码 review 要点
- jp.go: 提取 `appFlags()` 供 main 与测试复用；新增 `--max-record-bytes` IntFlag（Value=1048576，help 展示 1..67108864）；`main` 捕获 `app.Run` 返回错误（如非整数 N 的 flag 解析失败）并 `os.Exit(1)`；`runMain` 在非 --jsonl 分支用 `c.IsSet` 判别显式传入 `--on-error` / `--max-record-bytes`，任一显式传入即报用法错误退出 1，未显式传入（默认值）旧模式行为不变。
- jsonl.go: `resolveMaxRecordBytes` 校验 1..67108864（含边界），非法 N 退出 1；`runJSONL` 校验 on-error 与 max-record-bytes 后，在读取循环前 `jmespath.Compile` 一次并复用；`processJSONL` 改用有界读取 `readJSONLRecord`：按原始字节计长并剔除 LF/CRLF 终止符，长度 N 允许、N+1 判定记录错误，空白行在跳过前先查长，超长行按 stop/skip 语义处理（stop 退出 2、skip 有界丢弃后继续且最终退出 2）；底层 readErr（非 io.EOF）与 out.Write 失败返回 3；无错误返回 0。
- `readJSONLRecord` 内存有界：至多保留 `maxRecordBytes+2` 原始字节（足够在 CRLF 终止符下区分内容 N 与 N+1），其余按 64KB 块流式丢弃，不把整条超长记录累计在内存中。
- jsonl_test.go: 39 个用例，含既有 JSONL/on-error/旧模式回归与新增字节边界（N 与 N+1）、CRLF 计长、空白行超长、超长行 skip 有界恢复、stop 退出 2、readJSONLRecord 有界内存、resolveMaxRecordBytes 边界、非整数 N flag 解析失败、旧模式显式传入用法错误、旧模式默认不变。

## 端到端 CLI 实测（本地 review 佐证）
- `--help` 展示 `--jsonl`、`--on-error`（default "stop"）、`--max-record-bytes`（default 1048576）。
- 非整数 N（`--max-record-bytes=abc`）：打印 Incorrect Usage 并退出 1。
- `--max-record-bytes=0` / `67108865`：stderr 报 `Invalid value for --max-record-bytes`、退出 1。
- 旧模式显式 `--on-error=skip` / `--max-record-bytes=10`：stderr 报用法错误、退出 1。
- 旧模式默认（不传 jsonl 专用 flag）：`{"foo":"bar"}` → `"bar"`、退出 0。
- stop 超长（N=2，行 `345`）：保留首行输出、stderr 含 line 2、退出 2。
- skip 超长（N=2）：跳过超长行继续输出后续行、最终退出 2。
- 边界 N 允许 / N+1 退出 2；CRLF 不计入长度（N=10 的 CRLF 记录退出 0）。
- 空白行超长（N=2，行 `   `）：stderr 含 line 2、退出 2。
- `go test ./...` 39 个测试通过；bats 11/11 通过（test 8 为既有 skip）；jp-compliance OK。
