# Rule review：Compare(a, b UUID) int 与 util_test.go（本次实际执行）

- 结论：passed
- 基线（review scope，改动前）：`acd853931fb6283b7a17a71dbcaf414dd54e82a31b36e0877b870b3d32937eaf`（100 项）
- 当前（review scope）：`ac17ba2d0b5b6d2038d42bd99fa08f59f81e48fe6a356c4dcb832ff18680f68e`（101 项，仅新增 util_test.go 一项）
- source_snapshot：`3dabd01bdb7e7ddaa14175a361ed89112ea3f8056341d82edd55a6126dfa1768`（17 项）
- test_snapshot：`f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775`（6 项）
- 核对时间：2026-12-05T14:26:10Z

## 1. 变更范围（scope）

`git status --porcelain`：` M util.go`、`?? util_test.go`（新增）。`git diff --name-only`（已跟踪文件）仅 `util.go`。其余 `?? .ariadne/ .claude/ .codex/ .trae/ artifacts/` 为 Ariadne/运行时/产物目录，非业务源码变更。

逐文件核对 protected_paths（plan scope.protected_paths 及 scope.json 业务文件）：

- `git diff -- go.mod uuid.go version1.go version4.go version6.go version7.go node.go node_js.go node_net.go hash.go time.go sql.go null.go marshal.go dce.go doc.go json_test.go seq_test.go null_test.go sql_test.go uuid_test.go` 输出为空 → 全部受保护文件未变化。
- `git diff -- go.mod` 输出为空 → go.mod 未变（`module github.com/google/uuid`，无新增第三方依赖）。

符合 plan `scope.allowed_paths = [util.go, util_test.go, README.md]`；README 未改动（REQ-3/TODO-3 按需条款，GoDoc 已覆盖）。

## 2. 签名与公开文档

- 签名严格为 `func Compare(a, b UUID) int`（util.go:55），包级、导出。
- GoDoc 注释公开（util.go:46-54）：返回值 0/-1/+1；逐字节按无符号（0..255）比较 16 字节原始表示；首个不同字节决定结果；排序与文本格式/版本/时间戳语义无关；纯函数，可作 `sort.SliceStable` 比较器。

## 3. 实现语义

- `return bytes.Compare(a[:], b[:])`（util.go:56）。`UUID` 为 `[16]byte`，`a[:]`/`b[:]` 覆盖完整 16 字节；`bytes.Compare` 逐字节无符号比较，首个不同字节决定符号，末字节 byte[15] 参与比较。纯字节序，非版本位/时间排序。
- `bytes` 为标准库，包内 `uuid.go` 已使用，不改变依赖面；go.mod 未变。

## 4. 比较器性质与纯函数

- 反对称/可传递：`bytes.Compare` 定义全序。
- 纯函数：只读入参，不改 a/b 16 字节，`String()` 表示不变。

## 5. 测试核对（util_test.go）

- `TestCompare`：相等（equal_nil/equal_all_ff）、Nil<全FF、首字节差异、末字节 byte[15] 差异、首个不同字节决定、反对称 `Compare(b,a)==-want`、返回值 ∈ {-1,0,+1}、纯函数（a/b 值不变、a.String()/b.String() 不变）。
- `TestCompareEveryBytePosition`：16 字节逐一参与比较（含 byte[0]、byte[15]）。
- `TestCompareUnsignedBytes`：0x80 > 0x7F（byte 0/6/15），无符号而非 int8。
- `TestCompareNotVersionOrTimeOrdering`：首个不同字节方向与版本半字节相反时由首个不同字节决定；时间戳字段相同但后续字节不同仍按后续字节排序。
- `TestCompareTransitivity`：严格可传递（byte 0/byte 1）与相等可传递。
- `TestCompareSortStable`：`sort.SliceStable` 后相邻非降序，multiset 不变。

`gofmt -l util.go util_test.go` 无输出；`go vet ./...` 退出码 0。

## 6. 约束核对

- 不跳过旧用例：`util_test.go` 无 `t.Skip`/`t.SkipNow`/build tag（`//go:build`/`// +build`），既有用例全部保留。
- 不放宽断言：断言保持 -1/0/+1 严格语义。
- 不使用真实外部服务：`util_test.go` 无 `http`/`net`/`Dial`/`Listen`/`exec.Command` 等调用。

## 7. 违规项

无。允许目录、禁止文件、任务规则均满足。
