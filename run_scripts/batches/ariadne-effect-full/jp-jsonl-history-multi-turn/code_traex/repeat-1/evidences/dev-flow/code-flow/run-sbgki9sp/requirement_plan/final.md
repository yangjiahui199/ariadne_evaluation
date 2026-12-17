完成。

本轮按 `dev_flow/requirement_plan` 执行，为验证请求（不追加/删除/调整需求），结论如下：

**核验结果**
- 累计有效需求 REQ-001..REQ-029 与真实实现一致（`jp.go` 表达式入口与用法校验、`jsonl.go` JSONL 处理、`README.md` 文档、`jsonl_test.go` 测试）。
- 完整业务改动范围仅 `jp.go`（改）、`jsonl.go`（新增）、`jsonl_test.go`（新增）、`README.md`（改），全部落在计划可修改范围内，未触碰受保护路径与 `go.mod/go.sum`。

**实测 UT 与覆盖率（本轮重跑，真实输出与退出码）**
- `go test -count=1 ./...` → `ok github.com/jmespath/jp`，**exit 0**，48 个测试全部通过。
- `go test -count=1 -coverprofile=coverage.out ./...` → `ok ... coverage: 76.1% of statements`，**exit 0**。
- 实测覆盖率：**76.1% of statements**（不设额外阈值）。
- 手动核验位置表达式 / `-e` / 双入口 / 语法错误 / `--ast` / 实际开启 `--unquoted` / `--unquoted=false` / 退出码 0/1/2/3 与旧模式行为，均与 REQ-022..REQ-027 及退出码契约一致；**未发现回归，无需修复**。

**落盘产物**
- `artifacts/dev-flow/requirement-plans/result.json`：`{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`
- `plan.json` / `plan.md`：`plan_action=reused`，`invalidated_nodes=[]`，TODO-007（本地 review + UT + 覆盖率）置为 completed。
- `gate.json`：五项门禁全部 passed；`input.json` 更新为本轮 task；`changes.jsonl` 追加 reused 记录；`logs/06-verify.md` 保存本轮真实命令输出与退出码。