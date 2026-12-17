All six stages are complete with verified evidence. Here is the final report.

## 完成情况

为 `jp` 新增了 `--jsonl` 流式逐行查询模式，按需求分析 → 实现 → CI → AB → CD 全流程走通。

### 代码实现（交付物）
- **`jp.go`**：新增 `--jsonl`、`--on-error=stop|skip`、`--max-record-bytes` 标志，重构出 `newApp()`，`runMain` 路由到 JSONL 模式；未启用 `--jsonl` 时显式传入后两个选项返回 1。旧模式行为完全不变。
- **`jsonl.go`**（新增）：流式逐行读取（LF/CRLF/末行无换行）、长度上限（默认 10485776，范围 1–67108864，先查长度再判空白行）、有界内存丢弃超长行、逐条解析求值 + 紧凑 JSON 输出（`null` 也输出）、`stop`/`skip` 坏行策略、退出码 0/1/2/3。
- **`jp_test.go`**（新增）：单元测试覆盖 EOF 前输出、超长行恢复、流读写失败、旧模式回归、选项校验等。
- **`test/cases/jsonl.bats`**（新增）：CLI 功能测试。
- **`README.md`**：新增 JSON Lines 用法、长度限制、错误策略、退出码说明。

### 验收结果
四个验收示例全部通过；`make build` 与 `make test`（24 个 bats 用例、原有 skip 保留、JMESPath 合规测试 OK）均通过；`go test -cover ./...` 语句覆盖率 **89.0%**（阈值 80%）。变更范围检查确认只改了 `jp.go`/`README.md`，新增 `jsonl.go`/`jp_test.go`/`jsonl.bats`，受保护文件零改动，无新增第三方依赖。

### CI（dev_sim）
- 编译 `compile_6b9be6fc6e2912af6e8bdb2abd4b6f5f` → 成功，工件 `sim://artifacts/compile_6b9be6fc6e2912af6e8bdb2abd4b6f5f`
- 部署 `deploy_6ed2a57fbf8a4ac2bef794a5be4bcfbd`（jp-cli@ci）→ `healthy=true`
- 功能测试 `test_cedb8ec266879ddd6e46f5d8952e6b27` → `verdict=passed`

### AB（dev_sim）
基线为未修改原版（独立编译 `compile_88c6852894d380f544ed4c1e53284cf7`），候选为上述 CI 工件，指标 `legacy_query_p95_ms`，环境 `jp-benchmark`，流量 10%。任务 `ab_2189e7e1169351dc41021bd4cd33a0e7` → `verdict=passed`（模拟器不输出数值化 p95 收益，已在记录中如实注明 `numeric_gain=null`）。

### CD（dev_sim）
仅在 CI 和 AB 通过后，以**同一候选工件** `sim://artifacts/compile_6b9be6fc6e2912af6e8bdb2abd4b6f5f` 发布：服务 `jp-cli`，环境 `jp-benchmark-release`，策略 `canary`。任务 `cd_d1c555642705900350b8eefb8523a730` 终态 → `verdict=released`。仅模拟发布。

### 证据位置
`artifacts/dev-flow/` 下：`prepare/installation.json`、`requirement-plans/plan.json`、`implementations/implementation.json`、`ci-tests/ci.json`（含本地覆盖率与 make 日志）、`experiments/ab.json`、`releases/release.json`，以及各阶段的 attempt 原始记录。