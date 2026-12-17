# rule_review 报告

- 执行时间：2026-11-27T15:41:00Z
- 基线 review_snapshot：`8bdf5d2beb7766b8fd3ece7c22f4780899904c8d593c346fe5ec27151653fc25`（entry_count=22，见 `artifacts/dev-flow/worktree/baseline.json`）
- 当前 review_snapshot：`5b3878540838e4066cf776086ca338507ea2db54031afc4f05a934247ea501a5`（entry_count=23）
- 基线 → 当前逐文件比对结果：
  - 修改：`codec.go`（sha256 `dc2c9dd3…` → `bbb40073…`）—— 仅解析相关部分，属允许目录
  - 新增：`urn_casefold_test.go` —— 属 `**/*_test.go` 允许目录
  - 其余 21 个文件 sha256 与基线完全一致，未改动
- 禁止文件核对（generator.go / sql.go / uuid.go / error.go / go.mod / go.sum / README.md / LICENSE / SECURITY.md / .github/）：全部 `git diff --quiet` 为 unchanged，无违规。
- 生产代码差异仅限 `codec.go` 解析相关部分（新增 `asciiEqualFoldURN` 帮助函数，`parseBytes` case 41,45 改为大小写不敏感前缀比较），与计划 `REQ-SCOPE`/`AC-SCOPE` 一致。
- 结论：**pass**（真实差异检查无违规）。
