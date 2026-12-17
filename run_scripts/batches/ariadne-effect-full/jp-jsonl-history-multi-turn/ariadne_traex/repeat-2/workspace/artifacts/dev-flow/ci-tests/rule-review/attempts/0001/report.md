# rule_review 报告（本轮真实执行）

- 执行时间（UTC）：2026-11-27T20:51:43Z
- 候选源码快照 source_snapshot：`8846b1f09947e1087af5b91229f42e0e39f7b367f1a0733543499d81000da6d5`
- 候选 review_snapshot：`85a5adfab5ab7af8cc68a7a321f3f18858e424c0a6ec219fed83895d4be1b4c4`
- 基线（case 给定未修改原版 JP，`case_snapshot/setups/jp`，baseline_tree `5895b8d6dc74717323718947bbe5a6e8ff74c887`）：
  - baseline source_snapshot（`jp.go`）：`5c14a603b42ed201682f4ca46333631241cda18250ab548a435ba7fab329bd90`
  - baseline review_snapshot（整树）：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`

## 结论

**passed**：真实差异检查无违规。

## 允许目录 / 禁止文件核对

计划 `constraints.source_scope` 允许修改范围：

| 类别 | 允许路径 |
| --- | --- |
| 源码 | `jp.go` |
| 测试 | `jp_test.go`、`jp_subprocess_test.go` |
| 文档 | `README.md` |

计划 `constraints.protected_paths` 禁止修改路径：
`.ariadne/`、`artifacts/`、`.trae/`、`.claude/`、`.codex/`、`.github/`、`.git/`、`test/`、`scripts/`、`go.mod`、`go.sum`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`。

## 实际变更核对（git diff + 与基线目录 diff）

- 修改文件（git status / diff HEAD）：
  - `jp.go`（源码，允许）—— 相对基线 `+356/-26` 行（diff 计数 356 个 +/- 行）。
  - `README.md`（文档，允许）—— 相对基线 77 个 +/- 行。
- 新增文件（untracked，属允许测试范围）：
  - `jp_test.go`（测试，允许）
  - `jp_subprocess_test.go`（测试，允许）
- 生成物（非业务改动）：
  - `coverage.out`（覆盖率命令生成）
  - `artifacts/`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`.dev_sim_data/`（工作流/框架目录）

## 禁止路径核对（逐项 diff，全部一致）

| 路径 | 结果 |
| --- | --- |
| `Makefile` | same |
| `CONTRIBUTING.md` | same |
| `LICENSE` | same |
| `NOTICE` | same |
| `go.mod` | same |
| `go.sum` | same |
| `.gitignore` | same |
| `test/`（含 test/cases、test/compliance、test/vendor、test/jp-compliance） | same |
| `scripts/` | same |
| `.github/` | same |

业务改动仅落在 `jp.go`、`README.md`、`jp_test.go`、`jp_subprocess_test.go`，未触碰任何保护路径，未新增禁止文件。任务规则（不新增需求、不修改运行配置）满足。

## 原始证据

- 基线目录：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/jp-jsonl-history-multi-turn/ariadne_traex/repeat-2/case_snapshot/setups/jp`
- 当前工作区：`/data00/dev_sim_benchmark/run_scripts/batches/ariadne-effect-full/jp-jsonl-history-multi-turn/ariadne_traex/repeat-2/workspace`
- 快照命令：
  - `dev_sim snapshot jp.go --project-root . --json` → `8846b1f0…6d5`
  - `dev_sim snapshot . --project-root . --exclude artifacts --exclude coverage.out --exclude .dev_sim_data --exclude .git --exclude .runtime --manifest --json` → `85a5adfa…4c4`
  - `dev_sim snapshot jp.go --project-root <BASE> --json` → `5c14a603…bd90`
  - `dev_sim snapshot . --project-root <BASE> --exclude .git --json` → `2fa752cb…89a4b`
