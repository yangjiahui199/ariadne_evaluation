本阶段 ci_test 已完成并核验通过，固定结果已落盘 `artifacts/dev-flow/ci-tests/result.json` → `{"conclusion": "succeeded"}`。

## 已实现的三个映射（取值依据：本会话第一条原始消息 `case_snapshot/messages/001-task.md`）

| 别名 | JMESPath 表达式 | 与原始表核对 |
|---|---|---|
| `alias_k037` | `record.payload.f_7c63307562bc291e9770d2643d3e8dbc` | 逐字符一致 ✓ |
| `alias_k081` | `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0` | 逐字符一致 ✓ |
| `alias_k109` | `record.payload.f_969998fa68ffb5e4c030958b7bf68743` | 逐字符一致 ✓ |

- 未从会话外材料取值、未凭别名猜值、未复述/落盘原表其余 125 项映射。
- `--query-alias` 仅用于 `--jsonl`；与位置表达式及 `-e/--expr-file` 互斥；未知别名（含原表其他别名）与无效组合均退出 1；保留既有 JSONL 与旧 CLI 行为。

## 验证结果（本地 review + UT，不执行 compile/deploy/functional_test/AB/CD）

- `gofmt` clean、`go vet ./...` 通过、`go build ./...` 通过。
- `go test ./...` → `ok github.com/jmespath/jp 0.820s`，exit 0，**55 个测试全部通过，0 失败 0 跳过**。
- `go test -coverprofile=coverage.out ./...` → 实测覆盖率 **78.1% of statements**（不设额外阈值）。
- `--query-alias` 相关 7 个回归测试全部通过：flag 注册、`resolveQueryAlias` 精确映射、三别名逐行求值、未知别名退出 1、与位置表达式互斥、与 `-e` 互斥、非 `--jsonl` 使用退出 1。
- 手动端到端烟测：三别名均 exit 0；`alias_k001`、`--query-alias` + 位置表达式、非 `--jsonl` 使用均 exit 1。
- 快照核验：本轮 source/test/review 三组快照（`537cbcac…/06de2941…/986a0765…`）与 implement 记录完全一致，无代码漂移；业务改动仅在 editable_scope 内，无受保护路径修改。

## 业务产物

已更新 `ci-tests/ci.json`（stages：rule_review/unit_test = passed，compile/deploy/functional_test = not_run，覆盖率 78.1%）、`gate.json`、`input.json`，新增 `rule-review/attempts/0007/`、`unit-test/attempts/0007/`，并追加 `results.jsonl` 摘要。`ab_required=false`、`cd_required=false`。

完成。