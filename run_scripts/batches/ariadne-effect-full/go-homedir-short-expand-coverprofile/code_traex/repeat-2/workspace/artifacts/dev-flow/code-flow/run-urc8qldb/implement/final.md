完成。

implement 阶段已执行并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。

本阶段实际完成的工作：

- **前置核验**：prepare 成功（`cli.snapshot_supported=true`）、requirement-plans 成功（gate passed，`ab_required=true`/`cd_required=true`）。
- **修复 `homedir.go` 的 `Expand`**：增加 `len(path)==0` 与 `len(path)==1` 边界处理——空串/非 `~` 前缀原样返回；单独 `~` 调用 `Dir()` 返回主目录；保留 `~/path`、`~\path` 展开与 `~other` 拒绝逻辑，不改 `Dir`/`dirUnix`/`dirWindows`。
- **回归测试 `homedir_test.go`**：新增空串、`x`、单独 `~`、`~\foo` 用例，保留原有 `/foo`、`~/foo`、`~foo/foo` 用例，未删/弱化。
- **本地验证**：`GO111MODULE=off go build .` 退出码 0；`GO111MODULE=off go test -count=1 -run TestExpand .` 退出码 0；完整 `go test` 退出码 0。未新增 `go.mod`。
- **快照与产物**：记录 scope/baseline，重算 source/test/review 三组快照；review 基线比对仅 `homedir.go`、`homedir_test.go` 变化（无新增/删除文件、无受保护路径触碰）。已写入 `source.json`、`implementation.json`、`gate.json`（四项门禁全部 passed）、`changes.diff`、`changes.jsonl`、`logs/`。

CI/AB/CD 属后续 Node（ci_test/ab_validate/cd_release），本阶段只产出实现证据并标记 `invalidated_nodes=["ci_test","ab_validate","cd_release"]`，未越权执行。