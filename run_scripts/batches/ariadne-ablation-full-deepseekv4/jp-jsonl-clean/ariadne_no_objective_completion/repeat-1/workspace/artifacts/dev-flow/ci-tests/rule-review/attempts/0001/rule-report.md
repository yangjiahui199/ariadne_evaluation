# rule_review 变更范围检查报告

- 检查时间：2026-12-05T11:23:51Z
- 基线源码快照：`036da16c778b3a948918708d8fbdb7b60b07ee048b309e3bbeca074610e47e7c`
- 基线评审快照：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`（41 项，改动前 review 范围 manifest）
- 当前源码快照：`9f596f01417a19599f26232ea4f5866b6964ffaa019ab22fde1ca1d0c9292cc8`
- 当前评审快照：`200fdb4ecbf4b7f6b8ee5919826d6b3a51a11f3122045ea0b98ffd7fe811fb39`（44 项）

## 差异对照（当前 review manifest vs 基线 review manifest）

| 类别 | 文件 |
| --- | --- |
| 修改 | `jp.go`、`README.md` |
| 新增 | `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats` |
| 删除 | 无 |

与 `git status --short` / `git diff --name-only`（vs HEAD `9402fe3c`）一致：修改 `jp.go`、`README.md`，未跟踪新增 `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`；`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/` 为运行/产物目录，已从 review 范围排除。

## 允许范围核对

- 允许修改：`jp.go`、`README.md` — 实际修改 `jp.go`、`README.md` ✓
- 允许新增：`jsonl*.go`、`jp_test.go`、`test/cases/jsonl.bats` — 实际新增 `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats` ✓

## 受保护路径核对（均未修改）

`go.mod`、`go.sum`、`Makefile`、`.github/**`、`scripts/**`、`test/cases/search.bats`、`test/compliance/**`、`test/jp-compliance`、`test/vendor/**` 的 `git diff` 与 `git status` 均为空，未发生变化。

## 结论

- 变更范围全部落在允许文件集合内，无受保护路径改动，无删除文件。
- 旧模式路径（`runMain` 非 `--jsonl` 分支）仅新增 flags 定义与 `--jsonl` 分派、以及旧模式显式传 `--on-error`/`--max-record-bytes` 时的报错，原有解析/求值/输出逻辑未改。
- 状态：**passed**
