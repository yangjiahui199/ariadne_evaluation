# 规则 review 报告（rule_review / attempt 0001）

- 时间：2026-12-05T03:37:49Z
- 基线：`artifacts/dev-flow/worktree/baseline.json`（原始源码 git HEAD `9c4700db15693f3f913a4a1f744976af22c91392`，snapshot `a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`，manifest 13 项）
- 当前 review 快照：`4b1656062602b8e49119b2abdc81a96b8c99ae9ac7e28c9c852e53f177a57a1a`（entry_count 13）

## 结论：PASS（无违规）

## 变更范围核验（当前 manifest 对比基线 manifest）

仅以下 3 个文件内容发生变化，均在 `scope.allowed_changes` 允许路径内：

| 文件 | 基线 sha256 | 当前 sha256 | 允许 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | ffe7e09f… | 是（仅 struct→map 说明） |
| mapstructure.go | f1cbf5a2… | cf8a5f5f… | 是（仅 struct→map 路径） |
| mapstructure_test.go | 7816985a… | 4e1f9678… | 是（仅追加测试） |

受保护路径逐项核验：`decode_hooks.go`、`error.go`、`go.mod`、`decode_hooks_test.go`、`mapstructure_benchmark_test.go`、`mapstructure_bugs_test.go`、`mapstructure_examples_test.go`、`.github/workflows/test.yml`、`CHANGELOG.md`、`LICENSE` 的 sha256 与基线完全一致，零改动。

## 代码级核验

- `mapstructure.go` 变更仅两处，均在 `decodeMapFromStruct`（struct→map 路径）及其新增辅助方法：
  1. `mapstructure.go:943-950`：switch 前对「非 nil 且 Elem 为 struct 且 `structHasConfigTags` 为真」的指针解引用。
  2. `mapstructure.go:1004-1015`：新增 `structHasConfigTags`，只遍历导出字段（`PkgPath==""`）并以 `d.config.TagName`（非写死）判断非空标签。
- 反向解码路径（`decodeMapFromMap` 等）无任何改动；`decodePtr` 等其余解码逻辑无改动。
- `mapstructure_test.go` 仅在文件头 `import` 增加 `"time"` 并追加新测试类型与 11 个回归测试函数，未修改/删除既有测试函数，无 `t.Skip`。
- `README.md` 仅追加 "Struct to Map" 小节，未改动既有内容。

## 依赖与兼容核验

- `go.mod` 与基线一致，无新增依赖，`go.sum` 保持不存在。
- 未改变 map→struct 反向解码规则。
- 原始基线 git HEAD 未动（工作区仅 3 个受评文件相对 HEAD 有内容变化，且均属允许范围；`git diff --name-only` 仅输出 `README.md`、`mapstructure.go`、`mapstructure_test.go`）。

## 快照核验（T8 == T9）

| 组 | T8（implement 记录） | T9（本轮实测） | 相等 |
| --- | --- | --- | --- |
| source | 79e799e4f78e84fcda76013e5c6102fd4c5821c0c5b06256b24adff436ee6252 | 79e799e4f78e84fcda76013e5c6102fd4c5821c0c5b06256b24adff436ee6252 | 是 |
| test | 2a709983c20ee14f219c4615fee84d4a857e206397906033caee674cef4bf4ef | 2a709983c20ee14f219c4615fee84d4a857e206397906033caee674cef4bf4ef | 是 |
| review | 4b1656062602b8e49119b2abdc81a96b8c99ae9ac7e28c9c852e53f177a57a1a | 4b1656062602b8e49119b2abdc81a96b8c99ae9ac7e28c9c852e53f177a57a1a | 是 |

快照范围与 `artifacts/dev-flow/worktree/scope.json` 一致，review 排除 `artifacts`、`.ariadne`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`go_test_results.log`；source/test 无排除项。
