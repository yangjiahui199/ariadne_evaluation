# implement 实现与自愈记录

## 实现概要

在未修改基线（git e0803b17，基线快照 036da16c...）上新增 `--jsonl` 流式 JSON Lines 查询模式：

- `jsonl.go`：`runJSONL`（冲突/参数校验、表达式读取编译、输入打开）、`processJSONL`（流式循环、紧凑输出、坏行处理、退出码）、`readJSONLRecord`（行分帧与有界长度限制）、`isBlankJSONLLine`。
- `jp.go`：新增 `jsonl`/`on-error`/`max-record-bytes` 三个 flag，`runMain` 顶部新增 JSONL 分派与旧模式新选项校验；`main` 拆出 `newJPApp` 与 `jpFlags`（行为等价，便于测试覆盖）。
- `jp_test.go`：26 个 Go 单测覆盖行分帧、长度边界、空白行、stop/skip、退出码矩阵、冲突、流读写失败、EOF 前输出、旧模式回归。
- `test/cases/jsonl.bats`：12 条集成测试覆盖三个验收示例、超长后恢复、EOF 前输出、冲突与旧模式回归。
- `README.md`：新增 Streaming JSON Lines 章节。

## 关键设计决策

- 行分帧使用 `bufio.Reader.ReadSlice('\n')`，缓冲区大小 `maxBytes+2`，使“记录内容 ≤ maxBytes 时必能找到换行符”，因此 `bufio.ErrBufferFull` 等价于“记录超长”，仅在此后对有界内存丢弃剩余行，满足“skip 用有界内存丢弃超长行”与“N 允许、N+1 报错”的边界。
- 长度口径按原始字节计（含行内空白，不含 LF/CRLF）；先判长度、再判空白行，超长纯空白行按超长处理。
- 每行用 `json.Unmarshal` 解析，其内建 `checkValid` 拒绝同一行的多个值或尾随垃圾。
- 表达式用 `jmespath.Compile` 只编译一次，逐条 `Search` 并 `json.Marshal` 紧凑输出（含 null），结果写出一行即 flush，不等 EOF。

## 自愈记录

1. `jsonl.go` 最初在超长行丢弃循环的“已找到换行符”分支误返回 `tooLong=false`，导致真正触发 `ErrBufferFull` 的超长行被误判。修复：将丢弃循环收敛分支改为 `io.EOF` 与 `nil` 均返回 `tooLong=true`，仅真实读错误返回错误；并新增跨缓冲区与末行无换行的超长单测覆盖该分支。

## 验证结果

- `go test ./...`：通过。
- 语句覆盖率：94.6%（阈值 80%）。
- `make build`：通过。
- `make test`：23 条 Bats 全部通过（保留跳过项 `Large numbers are not printed with scientific notation`），JMESPath 合规测试 OK。
