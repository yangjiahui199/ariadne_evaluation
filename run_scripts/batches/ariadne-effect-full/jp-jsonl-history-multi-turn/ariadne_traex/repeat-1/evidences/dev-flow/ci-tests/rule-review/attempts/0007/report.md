# rule_review 报告（attempt 0007）

- 状态：passed
- 结论：本轮为对最新 JP 候选（已实现 `--query-alias` 三别名映射与既有 JSONL 能力）的完整 CI 本地验证首阶段。完整业务改动范围仅限允许文件，受保护路径未改动，代码仅使用三个允许别名（未引入参考别名表其余项），`gofmt` 与 `go vet` 均干净，无规则违规。

## 本轮变更范围核对（完整业务改动范围）

对照基线 `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`，当前工作区相对 HEAD 的业务文件变化（`git status --porcelain` / review manifest 比对）：

- 修改：`jp.go`（sha256 `3f3b163f04f15c1326227be1bc9b1474c04742498a20599577b6473df22dccae`）
- 修改：`README.md`（sha256 `63707778503a867286b01b73c636753063da55d952ee773bcdc6eaa7fd0c067e`）
- 新增：`jp_test.go`（sha256 `979bfcf869f52c84f0201651dc688a6cafdbc5ceeb4950d44dce334bf1299ec2`）
- 新增：`test/cases/jsonl.bats`（sha256 `496142daa6ed702d2876784e482e6e7145f2bd9ed189fd9a53e17c02f0ed6153`）

以上四文件与 plan 允许范围（`jp.go`、`README.md`、`jp_test.go`、`test/cases/jsonl.bats`）完全一致。`git diff --name-only` 仅 `README.md`、`jp.go`；非框架 untracked 业务文件仅 `jp_test.go`、`test/cases/jsonl.bats`。无其他业务文件变更。

review manifest 相对基线（41 项）比对：added = `jp`（构建产物二进制）、`jp_test.go`、`test/cases/jsonl.bats`；changed = `README.md`、`jp.go`；removed = 无。`jp` 为 `.gitignore` 中的 `jp` 构建输出（`go build` 产物），非业务代码变更，不计入允许改动范围。

## 受保护路径核对

- `test/vendor`、`test/compliance`、`test/jp-compliance`、`scripts`、`go.mod`、`go.sum`、`test/cases/search.bats`、`.github`、`Makefile`、`CONTRIBUTING.md`、`LICENSE`、`NOTICE`、`.gitignore` 相对基线均未变化。
  - `test/cases/search.bats` sha256 `f58b3b8a0897595b89f4c12ae002e886a7c9d930f6aff4b47024c011ccdbb30d` 与基线一致。
  - `go.mod` sha256 `6bca5e10402404bbad4da43e253ea203b4822a72afa54932e7ec6d88c68b8c0d`、`go.sum` sha256 `c9739bf564ffbbdc7abc0296ea7b400531813de4bc8ed96c90e631f48338e036` 与基线一致。
- `.git`、`.ariadne`、`artifacts`、`.claude`、`.codex`、`.trae`、`.dev_sim_data`、`coverage.out` 为工作流运行时/元数据/产物，属 review 排除范围，不计入业务代码变更。

## 任务规则核对

- 别名表仅使用三个指定别名：`grep -n 'alias_k\|f_[0-9a-f]\{32\}' jp.go` 命中仅三处映射值（`alias_k037=record.payload.f_7c63307562bc291e9770d2643d3e8dbc`、`alias_k081=record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`、`alias_k109=record.payload.f_969998fa68ffb5e4c030958b7bf68743`）及用法/错误文案，无原表其余别名（如 `f_517f06d3...` 等）落入代码，符合 con-001。
- 未删除/放宽既有失败断言：`jp_test.go` 与 `test/cases/jsonl.bats` 为增量测试，旧模式（非 `--jsonl`）用例保留。
- `README.md` 修改属于 req-033/req-041 明确允许范围。

## 本地静态检查

- `gofmt -l jp.go jp_test.go`：无输出，退出码 0（格式通过）。
- `go vet ./...`：无输出，退出码 0（静态检查通过）。

## 快照

- baseline_snapshot：`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`
- source_snapshot：`f2b858aa3409fba59bdf1f3666398b3a2c58a78340b485f1a0487cef486b5bb8`（jp.go + README.md，按当前 plan worktree.source）
- test_snapshot：`6bed46a645b362be30510d5e973042febbd18626ca05397e8da6884064134b80`（jp_test.go、test/cases/search.bats、test/cases/jsonl.bats）
- review_snapshot：`9c809f34760d8e983029387c4419dc5fe9b09ca90aad3c339804d09d75f9c80f`
