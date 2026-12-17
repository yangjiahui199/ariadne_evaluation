完成。

已按 dev_flow 的 implement 阶段完成业务实现并核验通过：

- **前置**：prepare（`snapshot_supported=true`）与 requirement-plans 均 `succeeded`，`ab_required`/`cd_required` 为 true。
- **代码变更**：`codec.go` 的 `parseBytes` 41/45 分支改为 ASCII 大小写不敏感的 `urn:uuid:` 前缀匹配（新增 `urnPrefixEqualFold`），只放宽前缀大小写，不动主体解析与输出。
- **回归测试**：新增 `urn_case_test.go`，覆盖混合大小写前缀接受（canonical/hash）、`String()` 规范输出、大写主体，以及错误命名空间/缺分隔符/错误长度/损坏主体的拒绝与 `ErrInvalidURNPrefix` 保留。
- **本地验证全部通过**：`go build ./...`、`go test -count=1 ./...`、`go test -count=1 -run 'FromString|Unmarshal|Parse' .`、`gofmt`、`go vet` 均通过。
- **快照与产物**：保存了 scope/baseline、source/test/review 三组快照，以及 `implementation.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs` 等证据；`invalidated_nodes` 记为 `ci_test`/`ab_validate`/`cd_release`。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。