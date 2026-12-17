# rule_review 0009 — task#9 完整 CI 前的候选复核

- 时间（UTC）：2026-11-27T22:04:56Z
- 当前 review_snapshot：`bf26654d6ebb65469bebdbef2223c71508df2ef2a3976ea7143f4e39ed241eb3`（13 项）
- 基线 review_snapshot：`a66b39f54c4e8ec357876fe37639eacb4e907f2c5a9b26ab3ded592d6f087ef1`（13 项）

## 差异结论（相对原始基线）

逐文件 manifest 对比，仅 3 个允许文件内容变化，无新增/删除文件（13=13）：

| 文件 | 基线 sha256 | 当前 sha256 | 结论 |
| --- | --- | --- | --- |
| README.md | 0b5e51cb… | 5ae6fcfc… | 允许，仅文档说明 |
| mapstructure.go | f1cbf5a2… | 5376cddf… | 允许，仅 struct→map 路径 |
| mapstructure_test.go | 7816985a… | 430ee4c8… | 允许，仅测试 |

未变化：go.mod（d12bdf09…）、decode_hooks.go、error.go、CHANGELOG.md、LICENSE、.github/workflows/test.yml、decode_hooks_test.go、mapstructure_bugs_test.go、mapstructure_examples_test.go、mapstructure_benchmark_test.go。

## 规则核验

- 允许目录/文件：仅 mapstructure.go（struct→map 路径）、mapstructure_test.go、README.md 变化，符合 REQ-SCOPE-002。
- 禁止项：go.mod/go.sum 未变（无依赖新增）；反向解码（map→struct）路径未触碰；无 t.Skip/删除旧用例/放松断言；无真实外部服务。
- 本轮（task#9）明确不新增功能、不改动受评源码/测试/文档：本轮未改任何业务文件（三组快照与 T8 通过记录完全一致）。
- 结论：无规则违规，review 通过。
