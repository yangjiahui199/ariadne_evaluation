# rule_review report (attempt 0001)

## Verdict
passed

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 业务改动仅 jp.go（改）、jsonl.go（新增）、jsonl_test.go（新增）；未触碰 test/vendor、.git、go.mod/go.sum 等受保护路径。 |
| 任务规则（本轮范围） | 通过 | 仅实现 JSONL 基础能力；未使用、未引用参考别名表（代码中 grep `alias_k` / `alias` 无匹配）。 |
| 真实差异核对 | 通过 | review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[jp.go]。 |
| gofmt / go vet | 通过 | `gofmt -l *.go` 空输出；`go vet ./...` 通过。 |

## 快照
- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d
- review_snapshot: b0a824440f0a33bf81e6902a50e49c8b359c6cae14fcfeff7a77802cfd985ce6 (entry_count=107)
- 结论：无违规，无越界修改。

## 代码 review 要点
- jp.go: 新增 `--jsonl` BoolFlag，并在 ast 分支之后、单文档分支之前分发到 `runJSONL`；既有单文档模式路径保持不变。
- jsonl.go: `runJSONL` 在读入前用 `jmespath.Compile` 只编译一次；`processJSONL` 用 `bufio.Reader.ReadString('\n')` 逐行读取，`TrimRight("\r\n")` 兼容 CRLF 与末行无换行；空白行（`TrimSpace=="")` 跳过但 lineNo 仍递增；坏 JSON 用 `json.Unmarshal` 报错含物理行号并返回 2 停止；每条结果 `json.Marshal` 紧凑输出并直接写 `out`（os.Stdout 无缓冲，stdin 开启时即时可见）。
- jsonl_test.go: 15 个用例覆盖基本输出/null/空白行/CRLF/末行无换行/空输入/数组结果/尾随空白/坏 JSON 停止与行号/语法错误在读前报错/运行时错误停止/流式即时输出。
