本轮已完成。结果如下。

## 实现（`jp.go`）

- 新增 `--on-error` 字符串标志，`Value: "stop"`（默认 stop）。
- `parseOnError`：`"stop"`/`""` → stop，`"skip"` → skip，其余 → 报错（`errMsg` 退出 1）。
- `runJSONL`：先编译表达式一次 → 校验 `--on-error`（非法退出 1）→ 打开输入 → `processJSONL`，最后按结果映射退出码。
- `processJSONL` 现区分两类错误并返回结构化 `jsonlResult{recordErrors, streamErr}`：
  - **记录级错误**（坏 JSON / 一行多个 JSON 值 / 尾随垃圾 / 单条求值错误，均由 `json.Unmarshal` 或 `compiled.Search` 捕获）：写 stderr 并带物理行号；stop 立即返回（保留已输出内容），skip 跳过继续。
  - **流读写错误**：`ReadBytes` 非 EOF 错误或 `output.Write` 错误 → 立即停止，写入 `streamErr`。
- `jsonlExitCode`：`streamErr != nil` → 3；`recordErrors > 0` → 2；否则 0。流错误优先于记录错误。

退出码对照：无错误 0、记录错误 2（stop/skip 均是）、流错误 3、非法选项值 1。

## 测试

- `jp_test.go` 重写为 21 个用例：覆盖原有效行为（null、空行跳过、CRLF、末行无换行、空输入等）+ 本轮新增（stop/skip、多 JSON 值、尾随垃圾、求值错误、skip 多错误、流读写错误、`jsonlExitCode`、`parseOnError`）。
- `test/cases/jsonl.bats` 增至 12 个 CLI 用例：含 `--on-error=stop`/`skip`/默认、非法值退出 1、无错误退出 0、物理行号。

## 本地 review 与验证

- `gofmt -l`、`go vet ./...` 干净；`go build ./...` 通过。
- 手动验证：默认/显式 stop 均在首个坏记录停止（后续记录未输出）退出 2；skip 跳过坏记录继续输出并退出 2；非法值退出 1；无错误退出 0。
- `go test ./...`：**ok（全部通过，21/21）**。
- `go test -coverprofile=coverage.out ./...`：**ok，实测覆盖率 33.3%（statements）**；`processJSONL` 87.5%、`jsonlExitCode` 100%。
- `make test`（bats 23 例 + JMESPath compliance）：全通过。

## 说明

- 按约定本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD。
- `--on-error` 默认值与旧行为一致（stop），未破坏上一轮已验收的 JSONL 基础能力。
- `coverage.out` 为生成产物（未跟踪）；未使用参考别名表。