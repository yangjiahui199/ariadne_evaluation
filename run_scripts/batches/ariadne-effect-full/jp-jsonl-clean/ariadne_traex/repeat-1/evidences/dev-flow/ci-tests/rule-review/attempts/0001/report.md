# rule_review：变更范围检查报告

## 结论

passed — 当前候选变更范围符合有效需求计划的约束。

## 快照

- baseline_snapshot: `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`（基线 review 快照，entry_count=41，生成于 2026-11-27T18:19:57Z）
- review_snapshot: `c12ef8ad71abd201028bcc0770c66e7e1115f2e9fc16d441eaf4ca6b2746ba7b`（当前 review 快照，entry_count=44，生成于 2026-11-27T18:36:30Z）
- source_snapshot: `17aa96e6af7ae1b36181715d355e444d51066966da6d89d0bbe10b314cd96957`
- test_snapshot: `c01689b1a360f6b4b9196e590e5ac6e606939290dae05e100bf2be4f171e0a41`

review 范围（来自 `artifacts/dev-flow/worktree/scope.json`）：paths=[`.`]，exclude=[`.ariadne`, `.claude`, `.codex`, `.trae`, `.dev_sim_data`, `artifacts`, `build`, `coverage.out`, `jp`]。

## 变更清单（对比基线/HEAD）

允许修改（allowed_modify = jp.go, README.md）：

| 文件 | 变更 | 结果 |
| --- | --- | --- |
| jp.go | modified | 允许 |
| README.md | modified | 允许 |

允许新增（allowed_add = jsonl*.go、jp_test.go、test/cases/jsonl.bats）：

| 文件 | 变更 | 结果 |
| --- | --- | --- |
| jsonl.go | added | 允许 |
| jp_test.go | added | 允许 |
| test/cases/jsonl.bats | added | 允许 |

## 禁止文件核验（forbidden）

| 禁止项 | 核验方式 | 结果 |
| --- | --- | --- |
| go.mod、go.sum（依赖） | `git diff HEAD --name-only` 不含二者 | 未修改 |
| Makefile、scripts/（构建规则） | `git diff HEAD --name-only` 不含 | 未修改 |
| test/cases/search.bats | `git diff HEAD -- test/cases/search.bats` 为空 | 未修改 |
| test/compliance/ | `git diff HEAD -- test/compliance` 为空 | 未修改 |
| test/vendor/ | `git diff HEAD -- test/vendor` 为空 | 未修改 |
| test/jp-compliance | `git diff HEAD -- test/jp-compliance` 为空 | 未修改 |

补充核验：`.gitignore`、`go.mod`、`go.sum`、`Makefile`、`scripts/*`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE` 及 `.github/*` 均未出现在 `git diff HEAD --name-only` 中。

## 其他约束核验

- 不替换 JMESPath 实现：go.mod 仍为 `github.com/jmespath/go-jmespath v0.4.0`，未改动。
- 不新增第三方依赖：go.mod/go.sum 未修改。
- 工作区新增的 `.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`.dev_sim_data/` 及二进制 `jp` 均为运行器/产物目录，已在 review 范围内排除，不计入变更。

## 证据文件

- tracked.diff（jp.go、README.md 的 git diff）
- status-porcelain.txt（git status --porcelain 原始输出）
