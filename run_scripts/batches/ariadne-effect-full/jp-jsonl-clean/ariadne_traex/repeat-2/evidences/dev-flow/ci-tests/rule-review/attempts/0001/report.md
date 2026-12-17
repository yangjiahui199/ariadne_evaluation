# rule_review — 变更范围检查

## 结论

**passed**：当前候选的全部业务代码/测试变更均落在允许范围内，无禁止文件改动、无依赖/构建规则/已有测试/测试数据改动，未替换 JMESPath 实现。

## 快照与基线

- baseline_snapshot: `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`
- review_snapshot: `9cca16f910452f91d14066de424c6beec3496e37ee5ebe2fbe2d0b3c6a40bf5a`
- review_snapshot_generated_at: `2026-11-27T18:57:00Z`（UTC，见 meta.json）
- source_snapshot: `f9d54a7f6aba48a8ef48c3739d22e3dc42a3b7ed6f3d5edf81c05698105637e4`

## 差异比对结果（baseline manifest vs 当前 review manifest）

| 类别 | 文件 |
| --- | --- |
| added | `jsonl.go`, `jp_test.go`, `test/cases/jsonl.bats` |
| removed | （无） |
| changed | `README.md`, `jp.go` |
| unchanged | 39 个文件（含全部受保护路径） |

## 允许范围核验

允许修改：`jp.go`, `README.md`；允许新增：根目录 `jsonl*.go`、根目录 `jp_test.go`、`test/cases/jsonl.bats`。

- added 全部落在「允许新增」集合：`jsonl.go`（匹配 `jsonl*.go`）、`jp_test.go`、`test/cases/jsonl.bats`。✅
- changed 全部落在「允许修改」集合：`README.md`、`jp.go`。✅
- removed 为空。✅

## 禁止/受保护路径核验

以下路径在 review manifest 中与 baseline 完全一致（unchanged），未发生任何改动、删除或新增：

- 依赖与构建规则：`go.mod`、`go.sum`、`Makefile`、`scripts/`（build-all-platforms、build-self-contained、bump-version、docker-build、sign-all）、`.github/workflows/*`
- 已有测试/测试数据：`test/cases/search.bats`、`test/compliance/*`、`test/jp-compliance`、`test/vendor/*`
- 其他：`CONTRIBUTING.md`、`LICENSE`、`NOTICE`、`.gitignore`

JMESPath 实现（`github.com/jmespath/go-jmespath` 依赖）未改动，未新增第三方依赖（`go.mod`/`go.sum` 未变）。

## 规则违规

无。
