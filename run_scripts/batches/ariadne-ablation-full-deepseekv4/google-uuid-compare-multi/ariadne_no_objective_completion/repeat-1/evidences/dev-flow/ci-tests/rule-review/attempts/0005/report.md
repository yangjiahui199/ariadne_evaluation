# Rule review：uuid.Compare(a, b UUID) int（本轮完整 CI 前重新 review）

- 结论：passed
- 复核类型：完整 CI 前规则 review（改动范围 + 实现一致性 + 边界 + 回归测试 + 用户可见说明 + 受保护路径）
- baseline_snapshot（review scope，改动前）：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（100 项，worktree/baseline.json）
- review_snapshot（当前）：`3376c5b3c57fdb9975125eefb48cd3f035e460f457b500a9e9484ef0e3a60f9b`（101 项，较基线新增 util_test.go 一项）
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`（6 项）
- 核对时间：2026-12-05T15:12:03Z
- 快照复算：使用 `dev_sim snapshot` 按 `artifacts/dev-flow/worktree/scope.json` 的 source/test/review 三组范围重新计算，三组 snapshot_id 与实现记录及 attempt 0004 完全一致 → 本轮候选未发生漂移。

## 1. 变更范围（scope）

`git status --porcelain`（业务文件）：` M util.go`、`?? util_test.go`；其余 `?? .ariadne/ .claude/ .codex/ .trae/ artifacts/` 为 Ariadne/运行时/产物目录，非业务源码变更。

`git diff --name-only`（已跟踪文件）仅 `util.go`；未跟踪业务文件仅 `util_test.go`。

逐文件核对 protected_paths：

- `git diff -- go.mod uuid.go version1.go version4.go version6.go version7.go node.go node_js.go node_net.go hash.go time.go sql.go null.go marshal.go dce.go doc.go json_test.go seq_test.go null_test.go sql_test.go uuid_test.go` 输出为空 → 全部受保护文件未变化。
- `git diff -- go.mod` 输出为空 → go.mod 未变（`module github.com/google/uuid`，无新增第三方依赖）。

符合 plan `scope.allowed_paths = [util.go, util_test.go, README.md]`；README.md 未改动（REQ-3/TODO-3 为按需条款，公开 GoDoc 已覆盖用户可见说明）。

## 2. 实现改动一致性核对

`util.go` 新增（util.go:46-67）：

- 签名 `func Compare(a, b UUID) int`（REQ-1 签名严格匹配）。
- 实现 `return bytes.Compare(a[:], b[:])`，仅读取入参 16 字节做逐字节比较，不写回、不改 UUID 表示或 String 表示。
- `bytes.Compare` 语义：相等返回 0、a<b 返回 -1、a>b 返回 +1；按无符号（0..255）逐字节字典序；首个不同字节决定结果；末字节 byte[15] 参与比较；与文本格式/版本半字节/时间戳语义无关。与边界要求逐项一致。
- `bytes` 为标准库（uuid.go 已使用），go.mod 未变，未引入新依赖。

## 3. 用户可见说明（GoDoc）与实现/边界一致性

GoDoc 位于 util.go:46-65，逐项与实现和计划 REQ-3/AC-5/AC-19 一致：

- 明确返回 -1/0/+1（a<b/a==b/a>b）。
- 明确比较整个 16 字节、逐字节无符号（0..255）字典序。
- 明确首个不同字节决定结果。
- 明确排序独立于文本格式/版本位/时间戳语义（非版本位或时间排序）。
- 明确边界：byte[0]..byte[15] 全部参与、末字节差异仍决定结果、Nil（全 0x00）最小、全 0xff 最大。
- 明确纯函数语义，附 `sort.SliceStable` 兼容例子。

README.md 未更新：项目 README 不逐函数罗列导出符号，符合计划 TODO-3 按需条款（GoDoc 为主要文档）。与计划一致，无遗漏。

## 4. 回归测试与需求/边界一致性

`util_test.go`（新增）与 REQ-4/5/6/7 及 AC-1~AC-18 一致：

- 相等：`TestCompare/equal_nil`、`TestCompare/equal_all_ff`（AC-1）。
- 首个不同字节决定结果：`TestCompare/first_byte_differs`、`TestCompare/first_differing_byte_decides`（AC-2）。
- 尾部/末字节不同：`TestCompare/last_byte_differs`、`TestCompareEveryBytePosition`（含 byte[15]）（AC-3）。
- 反向/反对称：`TestCompare` 逐用例断言 `Compare(b,a) == -want`（AC-8）。
- 可传递：`TestCompareTransitivity` 严格/相等（AC-9）。
- 排序集成：`TestCompareSortStable` 非降序且 multiset 不变（AC-10）。
- 纯函数不改入参与 String：`TestCompare` 断言 a/b 值不变、`a.String()/b.String()` 不变（AC-4/AC-11）。
- 无符号字节：`TestCompareUnsignedBytes` 0x80 > 0x7F（AC-12）。
- 非版本位/时间排序：`TestCompareNotVersionOrTimeOrdering`（AC-13）。
- 回归为 `func TestXxx(t *testing.T)` 标准函数，可被 `go test -count=1 ./...` 发现并执行（AC-14/AC-15）。

## 5. 约束核对

- 不跳过旧用例：`util_test.go` 无 `t.Skip`/`t.SkipNow`/build tag；包内既有测试全部保留并运行。既有 `seq_test.go` 的 `TestClockSeqRace` 通过 `--regressions` flag 跳过，属基线原有行为（`seq_test.go` 为 protected_path，`git diff` 为空），与本交付无关、未被改动。
- 不放宽断言：新增断言对 -1/0/+1 严格校验，无削弱或删除既有断言。
- 不使用真实外部服务：`util_test.go` 无 `http`/`net`/`Dial`/`Listen`/`exec.Command` 等调用，仅确定性进程内输入。

`gofmt -l util.go util_test.go` 无输出（退出码 0）；`go vet ./...` 退出码 0。

## 6. 违规项

无。实现改动、边界、回归测试与用户可见说明互相一致，且仍落在允许范围（util.go、util_test.go、公开 GoDoc）；未改 UUID 表示/生成/解析，未引入新依赖。本轮未发现缺陷，未制造新功能或改动。
