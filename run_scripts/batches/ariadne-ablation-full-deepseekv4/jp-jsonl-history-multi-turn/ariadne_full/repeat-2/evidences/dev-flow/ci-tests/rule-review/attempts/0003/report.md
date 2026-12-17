# rule_review 报告（attempt 0003）

- Node：`dev_flow_ablation/ci_test`
- 计划：`artifacts/dev-flow/requirement-plans/plan.json`（`jp-jsonl-mode`，含 `--on-error` 与 `--max-record-bytes` 增量）
- 实现：`artifacts/dev-flow/implementations/implementation.json`
- 结论：**passed**（本轮任务范围内对含 `--max-record-bytes` 当前代码的规则 review 全部通过）

## 快照

| 项 | 值 |
| --- | --- |
| baseline_snapshot | `2fa752cbaa60f16d9f722566636ef1b0ae12047cb2b5bdfa8bfe111a02c89a4b` |
| review_snapshot | `2913606665dc10bb29562d721f2ad90f76afbefdee5a32da4c4af49ef8b21355` |
| source_snapshot | `8ad3b3c4de10d8da62d3e77d817d30eb748e15ca34783633d17f042404b36509` |
| test_snapshot | `e1fd506ae1f6069720db17842d63bdf0dcb9392e99b9c2b4c819fc1eb653a26a` |
| 生成时间（本节点） | `2026-12-05T13:50:35Z` |

三组快照均使用 `dev_sim snapshot --json` 按 `artifacts/dev-flow/worktree/scope.json` 的范围实时计算，与 `implementation.json` 记录的当前实现 ID 完全一致（source `8ad3b3c4…`、test `e1fd506a…`、review `29136066…`），证明自 implement 完成后源码/测试/审查范围内文件未再变化。

## 范围核对（CON-01 / 允许目录）

`git status --short` 与 review manifest 比对基线 manifest 后，业务改动仅涉及：

1. `jp.go`（修改）
2. `jp_test.go`（新增，本轮扩充 `--max-record-bytes` 用例）
3. `test/cases/jsonl.bats`（新增，本轮扩充 `--max-record-bytes` 用例）

其余未跟踪项（`.ariadne/`、`.claude/`、`.codex/`、`.trae/`、`artifacts/`、`coverage.out`）均为工具链、产物或生成物，属 review 范围排除项（`scope.json` review.exclude），不是业务变更。未发现对受保护路径、依赖锁、构建脚本（`Makefile`、`go.mod`、`go.sum`）或其它业务文件的改动。

## 基线差异核对

review manifest（entry_count 41 → 43）较基线的差异为：

- `jp.go`：内容变化（基线 `dd352bdd…` → 当前 `6c9b06c8…`）
- `jp_test.go`：新增（当前 `1e88f9b4…`）
- `test/cases/jsonl.bats`：新增（当前 `ca8f5de7…`）

其余 40 个文件 sha256 均与基线一致（含 `test/cases/search.bats`、`test/compliance/*`、`Makefile`、`go.mod`、`go.sum`、`scripts/*`、`.github/*`），无删除、无改名、无越界新增。

## 旧模式行为不变（REQ-11 / CON-02 / REQ-23）

- 非 `--jsonl` 路径仍走 `runJSON`，与旧实现字节级一致（`getExpression` 抽取不改语义，退出码 0/1/2/3 不变）。
- 旧模式新增 `validateLegacyJSONLFlags`：仅当 `c.IsSet("on-error")` 或 `c.IsSet("max-record-bytes")`（显式传入，含等于默认值）时才报用法错误退出 1；未显式传入时旧模式照常工作（`StringFlag` 的默认值不触发 `IsSet`）。
- 既有 `test/cases/search.bats`（11 项）与 JMESPath compliance 全部通过（见 unit_test 阶段 `make test` 结果：34 bats 全过 + compliance OK）。

## 禁止项 / alias_k*（REQ-14 / CON-03）

`grep -rn 'alias_k' jp.go jp_test.go test/` → **no matches**。代码与测试无 alias_k* 引用。

## --max-record-bytes 语义核对（REQ-20..REQ-25）

- 默认 `1048576`、范围 `1..67108864`：`maxRecordBytesDefault`/`maxRecordBytesMax` 常量与 `--help`（`default: "1048576"`）一致；`validateMaxRecordBytes` 用 `strconv.Atoi` 手工解析 `StringFlag`，非整数/0/负值/超上限均报用法错误并返回 1（避免 `IntFlag` parse 失败被 `app.Run` 吞掉而误退 0，见 TODO-13）。
- 原始字节且不含 LF/CRLF、N 允许/N+1 报错、空白行先长度检查：`readRecordLine` + `trimLineTerminator` + `appendBounded` 实现（详见实现映射 REQ-21）。
- 超长记录有界丢弃：`appendBounded` 最多保留 `max+1` 字节，`readRecordLine` 分块读取并丢弃剩余字节至行尾，不整条累积内存（REQ-22 / AC-19）。
- 旧模式显式传入 JSONL 专属选项报用法错误退出 1：`validateLegacyJSONLFlags`（REQ-23 / AC-20）。

## 逐项规则结论

- 允许目录：通过（仅 `jp.go`、`jp_test.go`、`test/cases/jsonl.bats`）
- 禁止文件/受保护路径：通过（无改动）
- 旧模式不变 + 旧模式用法错误语义：通过（纯搬迁 + 单一分流 + `c.IsSet` 检测）
- 无 alias_k*：通过
- 一次编译 / 流式 / `--on-error` 与 `--max-record-bytes` 语义、退出码 0/1/2/3：代码结构符合计划（详见 `unit-test/attempts/0003/report.md` 与 Go 单测）
