# rule_review 报告（attempt 0007，完整 CI 重验）

- 结论：**passed**（重新核对当前候选，无缺陷、无违规改动，本轮未制造任何新改动）

## 变更范围核对（对照允许范围 util.go / 相关 _test.go / README / 公开 GoDoc）

- 已修改跟踪文件：仅 `util.go`（`git diff --name-only` = `util.go`；`git diff --name-only HEAD` 亦为 `util.go`）。
- 新增未跟踪 Go 文件：仅 `util_test.go`（`git ls-files --others --exclude-standard -- '*.go'`）。
- `go.mod` 未变更（`git diff --name-only -- go.mod` 输出为空）。
- `gofmt -l util.go util_test.go` 输出为空，退出码 0（改动文件格式规范）。
- `go vet ./...` 退出码 0，无告警。
- 文件 sha256 与实现记录及上轮 attempt 0006 一致，自实现快照后无代码漂移：
  - util.go = `00de0f5f1032046b875e3a76720251cbbf71d743ab8df0bac5e7109bd37788c6`
  - util_test.go = `6e6709ca6568ea4b5d28a2fad9563f06bc051d6ae40cd0e9698ffbf3af69f2e6`
  - README.md = `e9e3d6031bda6a59d6e3a49fd29ded6291100803a19424a459acf2021cfd19dd`
  - go.mod = `73da47b6338b00a082fd451aa35a3273d3adc09b8e9bba98dab01091e402af6e`

> 说明：`gofmt -l *.go` 会列出若干既有基线文件（dce.go/hash.go/node_js.go/node_net.go/null.go/uuid.go/version4.go）未格式化，但它们均不在本次 diff 中（`git diff --name-only -- <这些文件>` 输出为空），属于原始基线状态；本任务「不动原始基线」，不对其做任何改动。

## 实现逐项核对（uuid.Compare(a, b UUID) int）

函数体：`return bytes.Compare(a[:], b[:])`，`UUID` 为 `[16]byte`（uuid.go）。

| 检查项 | 结论 | 证据 |
| --- | --- | --- |
| 完整 16 字节比较 | 通过 | `a[:]`/`b[:]` 覆盖 `[16]byte` 全部 16 字节，`bytes.Compare` 逐字节比较到尾 |
| 首个不同字节决定符号 | 通过 | `bytes.Compare` 在首个不相等字节处返回，后续字节不再影响 |
| 末字节参与比较 | 通过 | `bytes.Compare` 比较到索引 15；测试 `less/greater_last_byte` 仅末字节不同 |
| 字节按无符号比较 | 通过 | Go `byte` 即 `uint8`（0..255），最高位非符号位；测试 `unsigned_00_lt_ff` / `unsigned_80_gt_7f` |
| 返回 -1/0/+1 | 通过 | `bytes.Compare` 文档契约即 0/-1/+1，非任意正负 |
| 非时间/版本顺序 | 通过 | 纯字节序，不读时间戳/版本位/变体位；测试 `bytewise_not_version` |
| 不改参数 / 不改 String | 通过 | `TestCompareDoesNotModify` / `TestComparePreservesString` |
| 全序（反对称、传递） | 通过 | `TestCompareAntisymmetric` / `TestCompareTransitive` |

## 回归场景与断言严格性核对

| 场景 | 覆盖用例 | 断言是否放松 |
| --- | --- | --- |
| 相等 | `equal_same` / `equal_reparsed` / `equal_nil` | 否（`got != want` → `t.Fatalf`） |
| 首个不同字节 | `less/greater_first_byte` / `sign_first_diff_ignores_later` / `less/greater_middle_byte` | 否 |
| 尾部不同 | `less_last_byte` / `greater_last_byte`（仅索引 15 不同） | 否 |
| 反向 | 各 less/greater 成对互逆；`TestCompareAntisymmetric`（sign 对称 + 零对称） | 否 |
| 排序集成 | `TestCompareAsSortComparator`（反向输入重排 + 与 `bytes.Compare` 参考序逐位一致） | 否 |
| 无符号边界 | `unsigned_00_lt_ff` / `unsigned_80_gt_7f` | 否 |
| 逐字节而非版本 | `bytewise_not_version` | 否 |
| 与 bytes.Compare 全对全一致 | `TestCompareMatchesBytesCompare` | 否 |

`util_test.go` 无 `t.Skip`、无 `t.Skipf`、无放宽的边界断言，也未改动既有 `*_test.go`，未使用真实外部服务。

## 文档一致性核对（公开 GoDoc / README）

- `util.go` 中 `Compare` 导出 GoDoc 明确：整个 16 字节无符号字典序（byte 0 先、byte 15 末、0..255 无符号、高位非符号位）、返回 -1/0/+1、非时间顺序（不看时间戳/版本位/变体位）、全序可作 sort 比较函数、不修改参数、含兼容例子（`Compare(a,b)==+1` / `Compare(b,a)==-1` / `Compare(a,a)==0`）。例子语义与实现一致（两 UUID 仅末字节 0x79 vs 0x78 不同，a>b）。
- README.md 未改动。需求允许「util.go 公开 GoDoc 或 README.md」二选一，GoDoc 已完整覆盖，README 无需变更，二者无冲突。
- 未新增导出 API、未改运行时代码行为（函数体与上轮一致，仅 `bytes.Compare`）。

## 结论

重新核对：实现、边界、回归测试与公开 GoDoc 说明全部一致，五类回归场景（相等、首个不同字节、尾部不同、反向、排序集成）均已覆盖且断言未放松。变更范围严格落在允许目录内，无禁止文件改动，未触碰原始基线。本轮未制造任何新功能或代码改动。rule_review = passed。
