# rule_review 差异与规则报告（attempts/0001）

- 基线 baseline_snapshot：`00f02105f7c8a97deb328109f76c4cb06c82cacb54e26856c37f831fa9bc176a`（`artifacts/dev-flow/worktree/baseline.json`，generated_at 2026-12-05T07:25:55Z）
- 当前 review_snapshot：`9000857be41a7564b9ee29b9e3b98b14c8c9768b9c6b086adca2d3723f57b293`（generated_at 2026-12-05T07:35:14Z）
- review 范围：`.`，排除 `artifacts`、`.ariadne`、`.trae`、`.claude`、`.codex`、`.dev_sim_data`（`artifacts/dev-flow/worktree/scope.json`）

## 结论：passed（无规则违规）

逐文件比对基线 manifest 与当前 manifest（两者均已用 `dev_sim snapshot --manifest` 计算）：

| 路径 | 基线 sha256 | 当前 sha256 | 变化 | 是否允许 |
| --- | --- | --- | --- | --- |
| gjson.go | f7f3d66c…c751a8 | 3dfb86d3…fe8a9d | modified | 允许（业务源码） |
| go.mod | d94eecd8…5478af93 | 22020a83…be66e28 | modified（仅 go 指令） | 允许（go 指令 1.12→1.23） |
| README.md | 018b03b6…7430c36 | a77494f6…b568c | modified | 允许（文档） |
| gjson_result_iter_test.go | （不存在） | 89bd25ab…087c555c | 新增 `*_test.go` | 允许（新增测试） |
| gjson_test.go | adcbf07b…733826d84 | adcbf07b…733826d84 | 不变 | 未修改既有断言 |
| go.sum | dfff87a7…f326379 | dfff87a7…f326379 | 不变 | 未修改依赖 |
| ci-fixtures/go-cache | a3d76943…2ad053f3 | a3d76943…2ad053f3 | 不变 | 未修改受保护目录 |
| LICENSE / SYNTAX.md / .github/* | 不变 | 不变 | 不变 | 未修改 |

`git diff` 确认：

- `gjson.go`：新增 `iter` import 及 `All()` / `Keys()` / `Values()` 三个方法，复用 `ForEach`，无既有 API 签名改动（+46 行）。
- `go.mod`：仅 `go 1.12` → `go 1.23`（+1/-1），`require` 块与 `go.sum` 完全未动。
- `README.md`：新增 “Range over a Result” 章节（+32 行）。
- `gjson_result_iter_test.go`：新增 12 个测试（未跟踪新文件，335 行）。
- `gjson_test.go`：无差异（`git diff -- gjson_test.go` 为空），既有断言未被修改。

## 规则核对

- allowed_modifications：仅涉及 `gjson.go`、新增 `*_test.go`、`README.md`、`go.mod` 的 go 指令 → 满足。
- forbidden：未修改 require/replace、未修改 go.sum、未修改既有测试断言、未改构建脚本、未引入新依赖、未从上游移植修复 → 满足。
- `preserve_ci_fixtures`：ci-fixtures/go-cache 哈希与基线一致，未被改动 → 满足。
