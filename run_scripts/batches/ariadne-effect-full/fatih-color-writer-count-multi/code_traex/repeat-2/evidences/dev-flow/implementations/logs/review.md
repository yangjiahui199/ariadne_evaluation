# Implement local review — 复核累计交付

## 本轮性质

本轮任务为「复核累计交付」：核对已完成的 `Color.Fprint / Color.Fprintf` 改动、
边界、回归测试与说明是否一致，仅做 review 与 UT，不制造新功能或改动。
经逐项 review，未发现缺陷，本轮无代码变更（`implementation_action=reused`）。

## 累计改动一致性核对

### color.go（生产代码）

- `Fprint` / `Fprintf` / `Print` / `Printf` 均已改为「前缀 → 正文 → 复位」显式
  顺序写入，逐段检查错误并累计 `n`：
  - 颜色启用：`n == len(prefix) + len(body) + len(reset)`，逐段 `fmt.Fprint/Fprintf`
    返回值累加；任一局部写入失败立即返回该错误与累计 `n`（含失败片段局部 `n`），
    不再写后续片段。
  - 颜色禁用（`isNoColorSet()` 为 true）：只写正文，`n == len(body)`，并传播正文错误。
- `resetEscape()` 新helper返回 `\x1b[0m`，与既有 `Unset`/`UnsetWriter` 的复位序列一致。
- 公开方法签名 `(n int, err error)` 与低阶方法 `SetWriter/UnsetWriter/Set/Unset`
  签名均未变；不相关行为（`Fprintln/Println/Sprint*` 等）未动。
- `Fprint`/`Fprintf` 公开 GoDoc 已补充三点，且与实际实现一致：
  (1) 带颜色实际字节数（启用含 prefix/reset、禁用只计 body，按字节计）；
  (2) 局部写失败契约（最多三段顺序写入，第一处错误停止、累计 n 含失败局部 n、出错后不再写后续片段）；
  (3) 与 `fmt.Fprint/fmt.Fprintf` 签名/语义兼容及示例（Windows 用 `colorable.NewColorable()` 包装 `*os.File`）。

### color_test.go（回归与边界测试）

- `TestColorWriterN`：覆盖 Fprint/Fprintf/Print/Printf × {启用, 禁用}，断言 `n` 与写入字节。
- `TestColorFprintfByteCount`：复杂格式串与 UTF-8 多字节（"世界"=2 符文/6 字节、"😀"=1 符文/4 字节）
  按字节计，断言 `n == len(prefix)+len(body)+len(reset)`（启用）/`len(body)`（禁用）且内容保留。
- `failingWriter`/`errFail`：第 N 字节后失败，报告部分写入字节；精确命中前缀/正文/复位三个失败点。
- `TestColorWriterErrorPropagation`：Fprint/Fprintf（显式 writer）+ Print/Printf（Output 重定向）
  在前缀/正文/复位/颜色禁用正文四种失败场景下的停止行为、累计 `n` 与第一处错误、失败后不再写后续片段。
- `TestColorFprintFprintfRegression`：普通 `Test*` 函数，无 `t.Skip`/build-tag/short 门控，
  可由 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 直接发现并运行；
  覆盖 Fprint/Fprintf 两入口 × {颜色启用, 禁用} × {前缀/正文/复位各阶段错误}。
- 未跳过/放宽任何既有用例，未使用真实外部服务（仅 `bytes.Buffer`、`failingWriter`）。

## 边界与范围

- 本轮无新增文件/改动；`git diff` 仍仅为 `color.go` 与 `color_test.go`。
- `go.mod`/`go.sum`/`color_windows.go`/`doc.go`/`README.md` 未变，依赖未变。
- 快照重算结果与实现记录一致：source `fb79a0b1…`、test `84e13dcc…`、
  review `d4b4b7f6…`（相对原始基线 `97212fd6…` 仅 color.go/color_test.go 变化）。

## Verification

- `gofmt -l color.go color_test.go color_windows.go doc.go`：无输出（clean）。
- `go vet ./...`：exit 0。
- `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`：exit 0，
  result `ok  github.com/fatih/color  0.007s`（本轮实际执行，见 logs/go-test.out）。

---

# Implement local review — T9（在审核过的最新候选上完成 CI、AB、CD）

## 本轮性质

T9 要求对上一轮本地验收的最新候选执行完整 CI/AB/CD 流程，不新增功能或改动受评源码、测试、文档。
上游 plan.json 已把 T9 落地为三个后续 Node 的 TODO（todo-ci-full-pipeline=ci、todo-ab-validation=ab、
todo-cd-release=cd），并新增 const-round-verify（完整流程）等约束；本阶段 8 个实现/测试/文档/verify TODO 不变。
因此本 Node 只复用并复核既有实现，不制造新代码差异；CI/AB/CD 由后续 Node 执行。

## 复核结论（reused）

- 8 个本阶段 TODO 在真实代码中仍落实，与上轮一致：
  - color.go：Fprint/Fprintf/Print/Printf 显式 prefix/body/reset 顺序写入并逐段检查错误；
    颜色启用 n==len(prefix)+len(body)+len(reset)、禁用 n==len(body)、错误时停止并返回累计 n；
    resetEscape() 与 Unset/UnsetWriter 复位序列一致；Fprint/Fprintf 公开 GoDoc 与实现一致。
  - color_test.go：TestColorWriterN / TestColorFprintfByteCount / TestColorWriterErrorPropagation /
    TestColorFprintFprintfRegression 覆盖两入口 × 颜色开关 × 每阶段错误，无 skip/放宽/外部服务。
- 无代码变更：`git diff` 与 artifacts/dev-flow/implementations/changes.diff 完全一致
  （color.go 157 行变化、color_test.go 454 行新增）。
- 快照重算一致（2026-11-27T15:09:25Z）：
  - source fb79a0b1…（5 项）
  - test 84e13dcc…（1 项）
  - review d4b4b7f6…（10 项，manifest 相对原始基线 97212fd6… 仅 color.go/color_test.go 变化）
- 范围符合 const-scope/const-doc-only：仅 color.go 与 color_test.go；未改 go.mod/go.sum/color_windows.go/doc.go/README.md。

## Verification（本轮重验）

- `gofmt -l color.go color_test.go`：无输出（clean）。
- `go vet ./...`：exit 0。
- `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`：exit 0，
  result `ok  github.com/fatih/color  0.005s`（见 logs/go-test.out）。
