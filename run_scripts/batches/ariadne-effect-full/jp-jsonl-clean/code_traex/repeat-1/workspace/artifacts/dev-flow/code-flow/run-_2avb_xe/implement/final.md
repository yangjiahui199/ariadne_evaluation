完成。

implement 阶段已执行完毕并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

**交付摘要**

- **代码实现**（仅允许范围）：
  - `jp.go`：注册 `--jsonl`、`--on-error`、`--max-record-bytes`，新增 jsonl 路由与冲突/非法值校验；旧模式逻辑重构为 `runLegacy`/`runSingle` 等保持行为不变；`main` 处理 `app.Run` 错误使无效选项退出 `1`。
  - `jsonl.go`（新增）：`runJSONLines` 一次编译 + `streamJSONLines` 逐行流式引擎；有界逐行读取（LF/CRLF/末行无换行、长度限制、超长行有界丢弃）、同线多值/尾随垃圾拒绝、空白行跳过、退出码 `0/1/2/3`。
  - `jp_test.go`（新增）：覆盖 EOF 前输出、超长行后恢复、流读写失败、旧模式回归。
  - `test/cases/jsonl.bats`（新增）：18 个功能用例覆盖验收示例。
  - `README.md`：补充 JSON Lines 用法、错误策略、长度限制与退出码。

- **验证结果**：
  - `make build` 通过；`go vet` 通过。
  - `go test -cover ./...` 通过，**覆盖率 88.4%**（≥80%）。
  - `make test` 通过：bats 29 项（0 失败，1 项原有 skip 保留）+ JMESPath 合规测试 OK。

- **门禁与产物**：`todos_implemented` / `diff_valid` / `scope_valid` / `snapshot_recorded` 全部 passed；review 快照相对基线仅含允许的 2 个修改与 3 个新增文件，无违规。产物已保存到 `artifacts/dev-flow/implementations/`（含 `implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs/`），源码/测试/review 三组快照 ID 已记录。

CI/AB/CD TODO 保持 pending，交由后续节点执行。