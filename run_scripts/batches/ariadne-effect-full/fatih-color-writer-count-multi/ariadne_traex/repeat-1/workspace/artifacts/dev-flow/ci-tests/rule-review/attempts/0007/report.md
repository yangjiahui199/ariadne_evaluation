# Rule Review 报告（attempts/0007）：完整 CI 前对当前候选的本地 rule review

- 节点：dev_flow/ci_test
- 计划：`fprint-bytecount`（`artifacts/dev-flow/requirement-plans/plan.json`）
- 基线快照（review baseline）：`97212fd6a6c4ab56e7a1be3bc71a256e24a6ce8be9e0ee67a8ddcfe08a5867ba`
- 当前 review 快照：`633df19732993ee2d3390d5e0cd37070ec8fc762c845ac59d3831dc8d94159b2`
- 当前 source 快照：`f5a7193a82bb87aa591ed7ff280d93e31e9b14bf92cb6101ae721077527f96aa`
- 当前 test 快照：`bccde8b6ad288306e0db5e0d20d50a9b6339b2c76309e380edc403897832bdad`
- 快照生成时间：2026-12-05T10:15:11Z

## 结论：passed

本轮按更新后的计划 `ci_scope.required_stages`（rule_review / unit_test / compile / deploy / functional_test 五阶段必需）重新对当前候选做本地 rule review。当前工作树 `color.go` / `color_test.go` 累计变更与上一轮复核一致，实时重算的 source/test/review 快照与上一轮完全相同（`f5a7193a…` / `bccde8b6…` / `633df197…`），即「上一轮本地验收复核通过、未再改动」的同一候选。逐项核对允许目录、禁止文件、依赖、签名与任务规则，未发现违规。

## 累计变更清单（相对基线）

- `color.go`：新增未导出辅助 `writeString`；重写 `Color.Fprint` 与 `Color.Fprintf` 方法体；为两者补充公开 GoDoc。
- `color_test.go`：新增 `TestColor_Fprint_ByteCount`、`TestColor_Fprintf_ByteCount`、`TestColor_Fprint_StopsOnWriteError`、`TestColor_Fprintf_StopsOnWriteError`，并新增 `failWriter` 测试替身（含 `errors` import）。
- `README.md`、`doc.go`、`color_windows.go`、`go.mod`、`go.sum` 均与基线一致（未改动）。

## 逐项规则核对

### 1. 变更文件范围（req-scope / acc-scope）

`git diff` 仅含 `color.go` 与 `color_test.go`，均在计划 `allowed_paths`（`color.go`、`color_test.go`、`doc.go`、`README.md`）内；禁止文件 `go.mod`、`go.sum`、`color_windows.go` 均未改动。

### 2. 模块依赖与低阶公开方法签名（req-no-deps）

- review manifest 中 `go.mod` sha256 `e533940b…`、`go.sum` `0464c362…` 与基线一致，未增删 require。
- `Fprint`/`Fprintf`/`SetWriter`/`UnsetWriter`/`Print`/`Printf`/`Println`/`Fprintln`/`Sprint` 系列公开方法签名均未变；`writeString` 为未导出辅助函数，不改变公开 API。

### 3. 行为边界（req-behavior / req-err-stop / req-fprint-n / req-fprintf-n）

- 启用颜色：`Fprint`/`Fprintf` 依次写 `c.format()` 前缀 → 正文（`fmt.Sprint` / `fmt.Sprintf`）→ 通用复位 `\x1b[0m`，`n` 累加三段真实写入字节（含 ANSI 前缀与复位字节）。
- 禁用颜色：直接 `return fmt.Fprint/Fprintf(...)`，`n` 只等于正文字节、无 ANSI。
- 首错即停：`writeString` 在 `err != nil` 时返回部分字节与该错误，`err == nil && n != len(s)` 时返回 `io.ErrShortWrite`；每个片段写入后立即检查错误并 `return n, err`，不再写后续片段。
- 复位仍为通用 `\x1b[0m`（与 `SetWriter`/`UnsetWriter` 一致），未改用 `wrap()`/`unformat()`，成功路径输出字节序列不变；`Print`/`Printf`/`Println`/`Fprintln`/`Sprint` 系列未改。

### 4. 回归测试合规（req-regression-tests / acc-reg-*）

- 两个打印入口 `TestColor_Fprint_*` 与 `TestColor_Fprintf_*` 对称覆盖。
- 覆盖启用/禁用颜色（`EnableColor()`/`DisableColor()` 显式固定状态），以及前缀/正文/复位三处写入错误的 error / short_write / partial_write_with_error 各 9 个子用例，断言 `n`、`err`、缓冲区内容与 `w.calls == failOn`（首错后不再写后续片段）。
- 全文件无 `t.Skip`、无 `//go:build` 排除；`git diff` 仅新增行、未删除或放宽既有断言；仅使用内存 `bytes.Buffer` 与本地 `failWriter`，无真实外部服务。

### 5. 公开说明（req-docs / acc-doc-*）

`color.go` 中 `Fprint`/`Fprintf` 公开 GoDoc 已覆盖启用/禁用颜色字节计数、首错即停与累计 `n`（含短写 `io.ErrShortWrite`）、`Fprintf` 按字节计并保留格式化内容、兼容性示例（数值与实现一致）。文档仅更新相关说明，未新增其他功能。

### 6. 平台策略（req-pipeline-policy）

本轮平台阶段仅使用模拟平台 `dev_sim`（repo `fatih/color`），不推送上游、不访问真实发布服务。

## 违规项

无。未发现越界文件、依赖变更、公开方法签名变更、跳过旧用例、放松断言、真实外部服务或文档越界。

证据：`diff.txt`（本目录）、`artifacts/dev-flow/worktree/baseline.json`、`artifacts/dev-flow/ci-tests/unit-test/attempts/0007/`（本轮 UT 证据）。
