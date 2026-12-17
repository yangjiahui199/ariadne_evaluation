# Rule review：util.go 公开 GoDoc 补充 Compare(a, b UUID) int（本轮实际变更：用户可见说明）

- 结论：passed
- 本轮实际变更：util.go 公开 GoDoc 新增/补充 `Compare(a, b UUID) int` 的用户可见说明（seq 7「更新用户可见的说明」）；`Compare` 实现与 `util_test.go` 为前序变更，一并纳入累计 scope 核对
- baseline_snapshot（review scope，改动前）：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（100 项，worktree/baseline.json）
- review_snapshot（当前）：`3376c5b3c57fdb9975125eefb48cd3f035e460f457b500a9e9484ef0e3a60f9b`（101 项，仅新增 util_test.go 一项）
- source_snapshot：`e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c`（17 项）
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`（6 项，与前序 attempt 0002 一致，本轮未改测试文件）
- 核对时间：2026-12-05T14:52:19Z

## 1. 变更范围（scope）

`git status --porcelain`：` M util.go`、`?? util_test.go`（新增）；其余 `?? .ariadne/ .claude/ .codex/ .trae/ artifacts/ .dev_sim_data/` 为 Ariadne/运行时/产物目录，非业务源码变更。

`git diff --name-only`（已跟踪文件）仅 `util.go`；未跟踪业务文件（排除运行时目录）仅 `util_test.go`。

逐文件核对 protected_paths（plan scope.protected_paths）：

- `git diff -- go.mod uuid.go version1.go version4.go version6.go version7.go node.go node_js.go node_net.go hash.go time.go sql.go null.go marshal.go dce.go doc.go json_test.go seq_test.go null_test.go sql_test.go uuid_test.go` 输出为空 → 全部受保护文件未变化。
- `git diff -- go.mod` 输出为空 → go.mod 未变（`module github.com/google/uuid`，无新增第三方依赖）。

符合 plan `scope.allowed_paths = [util.go, util_test.go, README.md]`；README.md 未改动（REQ-3/TODO-3 为按需条款，GoDoc 已覆盖用户可见说明）。

## 2. 本轮用户可见说明核对（util.go 公开 GoDoc）

- GoDoc 位于 util.go:46-65，函数签名 util.go:66，实现 util.go:67 `return bytes.Compare(a[:], b[:])`。
- GoDoc 明确：返回 -1/0/+1；逐字节按无符号（0..255）比较完整 16 字节原始表示；首个不同字节决定结果；排序与文本格式/版本位/时间戳语义无关（非版本位或时间排序）；纯函数可作排序比较器；附兼容例子 `sort.SliceStable` 对 UUID 切片排序。
- 边界说明：16 字节全部参与比较（byte[0]..byte[15]），末字节差异仍决定结果；Nil（全 0x00）为最小，全 0xff 为最大。
- 覆盖 plan AC-5/AC-19（公开 GoDoc + 兼容例子）。

## 3. 未改 UUID 表示/生成/解析

- `UUID` 表示 `type UUID [16]byte`（uuid.go）未改动：protected diff 为空。
- 生成（New/NewRandom/版本生成）与解析（Parse/ParseBytes/MustParse/FromBytes）相关文件（uuid.go/version*.go/node*.go/hash.go 等）diff 为空，逻辑未改。
- `Compare` 仅读取 `a[:]`/`b[:]` 做 `bytes.Compare`，不修改入参、不改变 UUID 表示或 String 表示。

## 4. 未引入新依赖

- util.go 新增 `import "bytes"`；`bytes` 为标准库，`uuid.go` 已使用，go.mod 未变（`git diff -- go.mod` 为空）。符合 plan CONST-3（允许标准库 bytes，不新增第三方依赖）。

## 5. 测试与约束核对（util_test.go）

- 前序回归文件 `util_test.go`（test_snapshot `f260d818…` 与 attempt 0002 一致，本轮未改动）：`TestCompare`、`TestCompareEveryBytePosition`、`TestCompareUnsignedBytes`、`TestCompareNotVersionOrTimeOrdering`、`TestCompareTransitivity`、`TestCompareSortStable`。
- 不跳过旧用例：无 `t.Skip`/`t.SkipNow`/build tag（`//go:build`/`// +build`）。
- 不放宽断言：断言保持 -1/0/+1 严格语义。
- 不使用真实外部服务：无 `http`/`net`/`Dial`/`Listen`/`exec.Command` 等调用。

`gofmt -l util.go util_test.go` 无输出（退出码 0）；`go vet ./...` 退出码 0。

## 6. 违规项

无。允许目录、禁止文件、任务规则均满足；本轮变更仅限 util.go 公开 GoDoc（用户可见说明），未改 UUID 表示、生成或解析，未引入新依赖。
