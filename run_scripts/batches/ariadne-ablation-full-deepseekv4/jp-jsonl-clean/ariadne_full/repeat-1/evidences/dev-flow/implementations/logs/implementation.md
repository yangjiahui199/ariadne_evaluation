# implement 实现记录

- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（plan_id=`jp-jsonl-streaming-query`）
- 结论：`succeeded`（实现阶段完成，待 CI 验证）
- 动作：`implemented`（首次实现）
- 生成时间：`2026-12-05T11:03:30Z`

## 前置核对

- prepare：`artifacts/dev-flow/prepare/installation.json` 结论 `succeeded`，`cli.snapshot_supported=true`，三处 skill `installed=true`。
- requirement_plan：`artifacts/dev-flow/requirement-plans/result.json` 结论 `succeeded`，门禁 5 项 passed。
- 本次 task 的需求调整已固化在 plan.json（REQ-JSONL-01..06、REQ-SCOPE-01、REQ-QA-01、REQ-CI-01、REQ-AB-01、REQ-CD-01 与 TODO-01..12）。

## 变更内容

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| jp.go | 修改 | 新增 `--jsonl`/`--on-error`/`--max-record-bytes` 三个 flag；runMain 增加 jsonl 分支的冲突/选项校验与非 jsonl 非法组合校验；抽出 readExpression；新增 errMsgCode 供退出码 3。旧模式路径保持不变。 |
| jsonl.go | 新增 | runJSONL/runJSONLStream/readJSONLRecord/appendBounded/isBlankLine/decodeJSONLRecord/writeJSONLResult：单次编译、逐行流式读取（LF/CRLF/末行无换行）、有界内存超长丢弃、坏行诊断与 stop/skip、紧凑 JSON 输出。 |
| jp_test.go | 新增 | 单元测试：逐行读取边界、单值解码、空白行、流式输出顺序与 null、stop/skip、超长恢复、求值失败、流读写失败、序列化失败、编译失败。 |
| test/cases/jsonl.bats | 新增 | Bats 用例：验收示例（skip/stop/超长/null/多值/文件/CRLF/expr-file/-c/冲突/非法组合/空输入）与旧模式回归。 |
| README.md | 修改 | 新增 JSON Lines Mode 章节，说明用法、长度限制、错误策略与退出码。 |

## 本地诊断（非 CI）

- `go build ./...` 通过。
- `go vet ./...` 通过。
- `go test ./...` 通过（含全部 jp_test.go）。
- `test/vendor/bats/libexec/bats test/cases` 通过（28 项，1 项原有 skip）。
- 手动冒烟：skip/stop/超长/null/多值/冲突/非法组合/空输入 等退出码与输出符合预期。

上述仅为局部诊断；完整规则 review、UT/覆盖率、编译、部署与功能测试属 ci_test，本 Node 不宣称其通过。

## 快照

- 原始 review 基线：`artifacts/dev-flow/worktree/baseline.json`（snapshot_id=`2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b`，entry_count=41）。
- 改动后 review：`artifacts/dev-flow/worktree/review-after.json`（snapshot_id=`0404b12699a82fcfa82a6ff47919113aad4cad2fcfca798a58945810b78dab10`，entry_count=44）。
- 源码快照：`source_snapshot=2d68f13cf9d522198c26206ac575636ee13eaf9b634493657dd7f3f2396aa0f3`（entry_count=10），见 `source.json`。

## 范围核对

review 清单比对（baseline → after）仅出现：

- 新增：`jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`
- 修改：`README.md`、`jp.go`

受保护路径（go.mod、go.sum、Makefile、scripts/、test/cases/search.bats、test/compliance/、test/jp-compliance、test/vendor/）零改动；无新第三方依赖；继续使用 go-jmespath。

## TODO 状态

- TODO-01..09：`已实现，待 CI 验证`（见 implementation.json）。
- TODO-10（ci_test）、TODO-11（ab_validate）、TODO-12（cd_release）：保持 pending，未标记完成。
