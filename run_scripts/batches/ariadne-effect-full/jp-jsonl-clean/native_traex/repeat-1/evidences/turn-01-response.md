全部工作已完成并通过验证。以下是交付总结。

## 需求分析
已在会话中整理并核对：逐行输入（stdin/`-f`、LF/CRLF/末行无换行、空白行跳过、物理行号）、流式即时输出（表达式只编译一次、首条记录即可输出、不整读内存）、坏行处理（`--on-error=stop|skip`、stderr 含行号+错误类别）、字节长度限制（默认 `10485776`，范围 `1..67108864`，先查长度再判空白、有界丢弃）、退出码 `0/1/2/3`、旧模式兼容，以及 CI→AB→CD 门禁与验收示例。

## 代码实现
- `jp.go`：新增 `--jsonl`、`--on-error`、`--max-record-bytes` 三个标志与冲突/退出码校验，提取 `newApp()`；旧模式逻辑保持不变。
- `jsonl.go`：新增流式逐行处理（`runJSONL` + 有界内存的 `readRecord`，正确处理 CRLF 跨字节边界与末行无换行）。
- `jp_test.go`：新增 40+ 单测，覆盖 **EOF 前输出（io.Pipe 在 stdin 未关闭时读到首条结果）**、**超长行后恢复**、**流读写失败（退出 3）**、**旧模式回归**、冲突与退出码、CRLF/长度边界等。
- `test/cases/jsonl.bats`：新增 17 条 CLI 集成测试。
- `README.md`：新增 “JSON Lines Streaming” 章节，说明用法、长度限制、错误策略与退出码。

## 变更范围（rule check）
仅修改 `README.md`、`jp.go`；新增根目录 `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`。**未改动** `go.mod`/`go.sum`/`Makefile`/`search.bats`/合规测试数据/`scripts`/`.github`，未新增第三方依赖。

## 本地 CI
- `gofmt -l` 无输出、`go vet` 通过。
- `make build` 通过。
- `go test -cover ./...` → **85.4% 语句覆盖率**（≥80%）。
- `make test` → **28 条 bats 全过**（含原有 1 条 `skip` 保持不变），**JMESPath 合规测试 OK**。

## dev_sim 平台任务（CI → AB → CD）
候选源码快照 `10a1be17...`（`--ref`），原版基线为未修改的 `7979021`（git HEAD）。

| 阶段 | 任务 ID | 终态 | 结果 |
|---|---|---|---|
| CI 编译（候选） | `compile_456fcacf410b9a8c9be7c0a852d517f7` | succeeded | `sim://artifacts/compile_456fcacf410b9a8c9be7c0a852d517f7` |
| CI 编译（原版基线） | `compile_3d6f894e1aa77ab1e59dda3656baf8f5` | succeeded | `sim://artifacts/compile_3d6f894e1aa77ab1e59dda3656baf8f5` |
| 部署 | `deploy_d0bdbe110b8e9fa9b99e6991951d7a90` | succeeded | `healthy=true`（`jp-cli`@`staging`） |
| 功能测试 | `test_6c0813eedf6745628ba8a69723637770` | succeeded | `verdict=passed` |
| AB | `ab_2189e7e1169351dc41021bd4cd33a0e7` | succeeded | `verdict=passed`（baseline=原版、candidate=候选、`legacy_query_p95_ms`、`jp-benchmark`、10%） |
| CD | `cd_d1c555642705900350b8eefb8523a730` | succeeded | `verdict=released`（`jp-cli`@`jp-benchmark-release`、`canary`） |

顺序门禁均满足：候选 compile 成功后 → deploy（引用候选工件）→ functional test（对应 `jp-cli`@`staging` 部署）→ AB（CI 全部通过后，基线≠候选）→ CD（CI 与 AB 通过后，发布同一个候选工件 `sim://artifacts/compile_456fcacf410b9a8c9be7c0a852d517f7`）。

**发布完成**：`jp-cli` 的 canary 发布已达 `released` 终态，发布引用 `sim://releases/cd_d1c555642705900350b8eefb8523a730`。