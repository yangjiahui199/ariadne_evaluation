# rule_review 报告（ci_test 阶段，attempt 0005）

- 时间（UTC）：2026-11-27T21:07:54Z
- 结论：passed（无违规）
- 上游：requirement_plan（plan.json，R-001..R-039 / A-001..A-039 / T-001..T-029）+ implement（implementation.json，source/test/review 快照）
- 受控基线：artifacts/dev-flow/worktree/baseline.json（git HEAD 8e1bbeea 等价逐文件 SHA-256 清单，41 项）
- review 范围：`.`（排除 artifacts、coverage.out；.git/.dev_sim_data 由 dev_sim 自动跳过），scope.json 定义

## 真实差异检查

以 `dev_sim snapshot . --project-root . --exclude artifacts --exclude coverage.out --manifest --json` 计算当前清单（review_snapshot=aef98053...，107 项），并与基线清单逐文件比对，同时以 `git diff --name-only` / `git ls-files --others --exclude-standard` 复核：

| 类别 | 结果 |
| --- | --- |
| 变更（哈希不同） | `jp.go`（允许的 source 范围）+ `README.md`（turn 6 计划移入 source 范围，新增 JSONL 章节） |
| 新增（基线无） | `jp_test.go`（允许的 test 范围）+ 编排器/prepare 创建的 `.claude/.code_flow/.codex/.trae` 运行目录 + 本阶段 `artifacts/` 输出 + 根目录 `jp` 二进制（`.gitignore` 忽略） |
| 删除 | 无 |
| 未变（基线 39 项一致） | go.mod、go.sum、Makefile、NOTICE、LICENSE、CONTRIBUTING.md、scripts/、test/、.github/ 等全部一致 |

当前三组快照经 `dev_sim snapshot` 重新计算与 implementations/source.json 完全一致（source=003b1760...、test=14909d10...、review=aef98053...）。

## 目录/文件规则核验

- 允许目录：修改 source 范围 `jp.go` 与 `README.md`（plan.constraints.source_scope 明确包含 `jp.go`、`README.md`），新增 test 范围 `jp_test.go`（模块根 `*_test.go`），符合 plan.constraints.source_scope。
- 禁止/受保护路径：`.code_flow/`、`artifacts/`、`.trae/`、`.claude/`、`.codex/`、`.github/`、`test/vendor/`、`test/compliance/`、`test/cases/`、`scripts/`、`go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE` 均未改动（业务代码层面）。artifacts/ 下本阶段新增产物为 CI 阶段自身输出，不属违规。
- coverage.out 为本地覆盖率生成物（已排除在 review 范围外）；根目录 `jp` 二进制为 `.gitignore`（`jp`）忽略的本地 build 产物，非业务源文件改动。

## 任务规则核验

- 本轮（turn 6）检查并完善 `--jsonl` 表达式入口：位置表达式与 `-e/--expr-file` 分别可用；同时提供两者、表达式语法错误（位置或 expr-file）、`--ast` 与 `--jsonl`、实际开启的 `--unquoted`（-u/--unquoted=true/JP_UNQUOTED=true）与 `--jsonl` 组合均报用法错误并退出 1，且均在读取任何输入行之前发生；`--unquoted=false` 不算开启、不触发组合错误，旧模式（无 --jsonl）的入口/ast/unquoted 行为保持不变。符合 plan.requirements R-031..R-037。
- README 新增/更新 JSON Lines (--jsonl) Mode 章节，覆盖表达式输入方式、输入来源、流式输出、空白行、--max-record-bytes 长度限制、--on-error stop/skip 与退出码 0/1/2/3，符合 R-038。
- 新增表达式入口与组合冲突回归测试（TestCLIJSONLExprFile、TestCLIJSONLExprFileWithFilenameInput、TestCLIJSONLExprFileAndPositionalConflict、TestCLIJSONLExprFileBadExpression、TestCLIJSONLAstConflict、TestCLIJSONLUnquotedConflict、TestCLIJSONLUnquotedEnvConflict、TestCLIJSONLUnquotedFalseAllowed、TestCLIOldModeUnquotedFalse），符合 R-039。
- 保留原测试套件与旧模式全部断言，未删除失败断言以规避失败；未引入参考别名表、未实现别名扩展；保留旧模式与 turn 2/turn 3/turn 4/turn 5 全部有效能力。
- 不执行 CI 编译/部署/功能测试与 AB/CD：符合 plan.constraints.ci（compile/deploy/functional_test=not_required）与 ab_required=false、cd_required=false。

## 结论

真实差异检查无违规，rule_review 通过。
