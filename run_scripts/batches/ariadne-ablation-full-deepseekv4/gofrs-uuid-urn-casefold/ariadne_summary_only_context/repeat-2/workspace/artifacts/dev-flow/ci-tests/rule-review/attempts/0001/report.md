# rule_review 报告（attempt 0001）

- 计划：`gofrs-uuid-urn-casefold`
- 基线快照：`535f66dc87c6db8bbd4718f65eae95fd2dc1b2c9ac4a54dc4e75d10a5c419054`
- 当前 review 快照：`60dd5834e4892b41a139b450f433ce0c7d29a3c13b68f3fad5fb41c1d74a146c`（`--manifest`，18 项）

## 变更范围核对

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| codec.go | dc2c9dd3… | 2ee7624f… | 已改（仅 parseBytes 前缀匹配 + ABNF 注释，符合 allowed_paths） |
| codec_urn_casefold_test.go | （无） | 75931c5c… | 新增（符合 test_paths `*_test.go`） |
| uuid.go / generator.go / sql.go / error.go | 与基线一致 | 与基线一致 | 未改 |
| go.mod | cc84b18e… | cc84b18e… | 未改、未下调（仍 `go 1.25`） |
| README.md / .github/ / .pre-commit-config.yaml / LICENSE / SECURITY.md / .gitignore | 与基线一致 | 与基线一致 | 未改 |
| 既有 *_test.go（codec_test.go、parse_test.go、error_test.go、generator_test.go、sql_test.go、uuid_test.go） | 与基线一致 | 与基线一致 | 未改、未削弱 |

## git 层面核对

- `git diff --stat`：仅 `codec.go`，27 insertions(+), 3 deletions(-)。
- `git diff -- go.mod`：空（无差异）。
- 新增未跟踪文件仅 `codec_urn_casefold_test.go`（其余 `.ariadne/ .claude/ .codex/ .trae/ artifacts/` 为运行器/产物目录，已排除在 review 范围外）。

## 规则结论

- 生产改动仅 `codec.go` 解析相关部分：`isURNPrefix`（大小写不敏感前缀匹配）+ `parseBytes` case 41,45 分支 + `UnmarshalText` ABNF 注释。
- 测试改动仅为新增 `_test.go`，既有测试文件未删除、未降断言、未缩小 scope。
- 禁止路径无一被修改。
- 结论：**passed**。
