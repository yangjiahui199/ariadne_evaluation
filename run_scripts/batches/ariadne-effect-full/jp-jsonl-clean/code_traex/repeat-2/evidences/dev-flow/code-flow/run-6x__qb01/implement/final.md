完成。implement 阶段已完成并核验通过，固定结果文件已写入 `{"conclusion": "succeeded"}`。

## 交付摘要

**前置确认**
- `prepare` succeeded（CLI 0.2.9，`snapshot_supported=true`）
- `requirement-plans` succeeded（plan.json 中 IMPL-1..4 为有效实现 TODO）

**代码实现**
- `jp.go`：新增 `--jsonl` / `--on-error` / `--max-record-bytes` 三个选项，抽出 `appFlags()`，在 `runMain` 中做选项校验与路由（未启用 `--jsonl` 时显式传入 `--on-error`/`--max-record-bytes` 返回 1）。
- `jsonl.go`（新增）：`runJSONL`（选项冲突/值校验/表达式一次性编译/文件打开）、`streamJSONL`（逐行流式处理、即时输出、坏行诊断、退出码语义）、`readRecord`（有界内存逐行读取，兼容 LF/CRLF/末行无换行，先查长度再判空白）。

**测试**
- `jp_test.go`（新增）：覆盖 EOF 前输出、超长行恢复、流读写失败、旧模式回归及各项错误路径。
- `test/cases/jsonl.bats`（新增）：覆盖全部验收示例与选项冲突。

**README**
- 新增 "JSON Lines Mode" 章节，说明用法、`--max-record-bytes` 默认值与范围、`--on-error` 策略、退出码。

**本地核验**
- `make build` ✅、`make test` ✅（24 条 bats + JMESPath 合规测试，原 skip 项保留）、`go vet` ✅
- 包语句覆盖率 **89.5%**（阈值 80%）

**范围合规**
- 仅修改 `jp.go`、`README.md`；新增 `jsonl.go`、`jp_test.go`、`test/cases/jsonl.bats`。review manifest 对比确认无禁止文件改动，无新第三方依赖、未替换 JMESPath。

**快照与产物**
- source/test/review 快照已用 `dev_sim snapshot` 计算并落盘（`source.json`、`gate.json`、`implementation.json`、`changes.diff`、`changes.jsonl`、`logs/` 均已写入）。
- `invalidated_nodes: ["ci_test","ab_validate","cd_release"]`。