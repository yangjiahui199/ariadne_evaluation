# Rule review：Compare(a, b UUID) int 与 util_test.go

- 结论：passed
- 基线（review scope，改动前）：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（100 项）
- 当前（review scope）：`ac17ba2d0b5b6d2038d42bd99fa08f59f81e48fe6a356c4dcb832ff18680f68e`（101 项）
- 核对时间：2026-12-05T13:47:36Z

## 1. 变更范围（scope）

用 `dev_sim snapshot . --exclude artifacts --manifest` 与 `artifacts/dev-flow/worktree/baseline.json` 逐文件比对：

- 新增：`util_test.go`
- 修改：`util.go`（新增 `bytes` 导入 + `Compare` 函数）
- 删除：无
- 其余文件（含 `uuid.go`、`version1.go`、`version4.go`、`version6.go`、`version7.go`、`node*.go`、`hash.go`、`time.go`、`sql.go`、`null.go`、`marshal.go`、`dce.go`、`doc.go`、`go.mod` 及全部既有测试）均未变化。

符合计划 `scope.allowed_paths = [util.go, util_test.go, README.md]`；未触碰任何 `protected_paths`。`git status` 与 `git diff --stat`（仅 `util.go | 14 ++++++++++++++`）一致。README 未改动（符合计划 REQ-3/TODO-3 的按需条款）。

## 2. 签名与公开文档

- 签名严格为 `func Compare(a, b UUID) int`（util.go:55），包级、导出。
- GoDoc 注释存在且公开（util.go:46-54），明确说明：
  - 返回值语义：`0 if a == b, -1 if a < b, +1 if a > b`；
  - 逐字节、按无符号值（0..255）比较 16 字节原始表示；
  - 首个不同字节决定结果，排序与文本格式、版本、时间戳语义无关；
  - 纯函数，可用作普通字典序比较器（例如 `sort.SliceStable`）。

## 3. 实现语义

- 实现为 `bytes.Compare(a[:], b[:])`（util.go:56）。`UUID` 为 `[16]byte`（uuid.go:19），`a[:]`/`b[:]` 覆盖完整 16 字节。
- `bytes.Compare` 逐字节按无符号值比较，等价于 0..255 字典序：首个不同字节决定符号，`byte[15]`（末字节）参与比较。
- 不读取/不修改版本半字节（byte[6] 高半字节）或时间戳字段作为独立键，纯字节序，因此“非版本位或时间排序”。
- `bytes` 为标准库，且已在 `uuid.go` 导入使用，不新增第三方依赖，`go.mod` 未变。

## 4. 比较器性质与纯函数

- 反对称：`bytes.Compare` 满足 `Compare(a,b) == -Compare(b,a)`（全序）。
- 可传递：`bytes.Compare` 定义全序，满足 `a<b && b<c => a<c`、`a==b && b==c => a==c`。
- 纯函数：`bytes.Compare` 只读入参，不修改 `a`、`b` 的 16 字节；`String()` 表示逐字节不变。

## 5. 测试核对（util_test.go）

表驱动/结构化用例覆盖验收 AC-1~AC-13：

- `TestCompare`：相等（Nil、all-FF）、Nil < 全 FF、首字节差异、末字节（byte[15]）差异、首个不同字节决定结果、反对称 `Compare(b,a) == -want`、返回值 ∈ {-1,0,+1}、纯函数（`a`/`b` 值不变、`a.String()`/`b.String()` 不变）。
- `TestCompareEveryBytePosition`：16 个字节位置逐一参与比较（含 byte[0]、byte[15]）。
- `TestCompareUnsignedBytes`：0x80 > 0x7F（byte 0/6/15），按无符号而非 int8。
- `TestCompareNotVersionOrTimeOrdering`：首个不同字节方向与版本半字节相反时由首个不同字节决定；时间戳字段相同但后续字节不同时仍按后续字节排序。
- `TestCompareTransitivity`：严格可传递（byte 0、byte 1）与相等可传递。
- `TestCompareSortStable`：`sort.SliceStable` 用 `Compare < 0` 排序后相邻非降序，且 multiset 不变。

`gofmt -l util.go util_test.go` 无输出（格式正确）；`go vet ./...` 退出码 0。

## 6. 违规项

无。允许目录、禁止文件、任务规则均满足。
