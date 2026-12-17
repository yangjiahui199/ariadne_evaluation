# rule_review report (attempt 0002)

## Verdict
passed

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 业务改动仅 jp.go（改）、jsonl.go（新增）、jsonl_test.go（新增）；test/vendor、.git、go.mod、go.sum 等受保护路径均未改动（`git status --short -- test/ go.mod go.sum` 为空）。 |
| 任务规则（本轮范围） | 通过 | 本轮只实现 --jsonl 上的 --on-error=stop|skip；代码 grep `alias_k` / `alias` 无参考别名表内容，未使用、未引用、未复制别名表。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[jp.go]。 |
| gofmt / go vet | 通过 | `gofmt -l jp.go jsonl.go jsonl_test.go` 空输出；`go vet ./...` 通过。 |

## 快照
- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d (entry_count=105)
- review_snapshot: b227070bd2249d3fa4b9eabe57e16649a4dd507d4a41cdd0065296b960c94059 (entry_count=107)
- 结论：无违规，无越界修改。

## 代码 review 要点
- jp.go: 新增 `--on-error` StringFlag（Value="stop"，help 可见），保留既有 `--jsonl` 与旧单文档模式路径；`runMain` 在 jsonl 分支分发到 `runJSONL`，旧模式行为不变。
- jsonl.go: `resolveOnError` 空值回退 stop、仅接受 stop/skip、非法值返回 1；`runJSONL` 校验 on-error 后在读取循环前 `jmespath.Compile` 一次并复用；`processJSONL` 用 `json.Unmarshal` 保证每行恰好一个 JSON 值（坏 JSON、同一行多个 JSON 值、尾随垃圾均解析失败），四类记录错误（解析/求值/marshal）经 `errMsgTo` 报物理行号；stop 首错即停返回 2、skip 跳过继续但曾出现记录错误最终返回 2；底层 `out.Write` 失败与 readErr（非 io.EOF）返回 3；无错误返回 0。
- jsonl_test.go: 25 个用例覆盖基本输出/null/空白行/CRLF/末行无换行/空输入/数组结果/尾随空白/坏 JSON 停止与行号/语法错误读前报错/运行时错误停止/流式即时输出，以及 skip 跳过坏 JSON/求值错误、skip 无错误退出 0、同一行多个 JSON 值行号、尾随垃圾行号、求值错误退出 2、读/写错误退出 3、非法 --on-error 退出 1、resolveOnError 映射。

## 端到端 CLI 实测（本地 review 佐证）
- 默认 stop：坏 JSON 第 2 行 → stderr 含 `line 2`、保留首行输出、退出 2。
- `--on-error=skip`：跳过坏 JSON 继续输出后续行、退出 2。
- `--on-error=invalid`：stderr 报 `Invalid value for --on-error`、退出 1。
- 尾随垃圾 / 同一行多个 JSON 值：stderr 含 `line 2`、退出 2。
- 求值错误 skip：两行均报 `line 1`/`line 2`、退出 2。
- 正常输入：退出 0。
- `--help` 展示 `--on-error`（default "stop"）。
