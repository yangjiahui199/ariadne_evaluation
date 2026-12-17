# rule_review 报告（CI 阶段 1/5）

- 基线快照：`036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c`（未修改原版 JP，git `e0803b17`，路径 jp.go/go.mod/go.sum）
- 当前 review 快照：`8d6ef2fb5d737ab6f97c8072c4ef21ea147c64dcded9aa84747039d7a5dad8f6`（44 项，覆盖源码/测试/受保护路径）
- 当前源码快照：`9fef3ecfa2efaf84cabbbee874081054767478600fe56e829dfc8b3e08bf99a5`

## 1. 变更范围核对（git 权威对照）

`git status --porcelain`（排除 Ariadne 运行目录 .ariadne/.claude/.codex/.trae/artifacts 与 .dev_sim_data）显示：

| 类型 | 文件 |
| --- | --- |
| modified | `jp.go`、`README.md` |
| added (untracked) | `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats` |

- `git diff --name-status`：仅 `M README.md`、`M jp.go`。
- `git diff -- go.mod go.sum Makefile .github test/cases/search.bats test/compliance test/jp-compliance test/vendor` 输出为空（0 行），受保护路径零改动。
- `go.mod`/`go.sum` 未修改 → 依赖声明与版本未变化，未新增第三方依赖（仍使用 `github.com/jmespath/go-jmespath` v0.4.0 与 `github.com/urfave/cli` v1.22.5）。

## 2. 允许/禁止路径判定

- 允许修改：`jp.go`、`README.md` ✅
- 允许新增：`jsonl*.go`（`jsonl.go`）、`jp_test.go`、`test/cases/jsonl.bats` ✅
- 禁止修改（均未改）：`go.mod`、`go.sum`、`Makefile`、`.github/**`、`scripts/**`、`test/cases/search.bats`、`test/compliance/**`、`test/jp-compliance`、`test/vendor/**` ✅

## 3. 结论

变更范围符合 REQ-007 / CON-001..CON-004 / ACC-011。**rule_review = passed**。
