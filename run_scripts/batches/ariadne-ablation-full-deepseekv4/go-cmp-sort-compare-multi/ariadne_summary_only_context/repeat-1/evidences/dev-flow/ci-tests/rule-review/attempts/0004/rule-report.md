# rule_review 报告（attempt 0004）

- 检查时间：2026-12-04T14:27:08Z
- 对比基线：`git diff` 工作区相对 HEAD `85590279`（"Benchmark baseline"）。
- 说明：本轮聚焦 REQ-11 / ACC-9 的回归测试改动 review，确认三类场景（int 比较器、旧 bool less、非法签名/类型化 nil）在 SortSlices 与 SortMaps 上分别覆盖，且未跳过旧用例、未放松既有断言、未引入真实外部服务。工作区实现与 `implementations/source.json` 记录一致（4 个允许文件未再改动）。

## 1. 规则门禁（允许文件 / 禁止文件 / 依赖）

| 检查项 | 结果 | 证据 |
| --- | --- | --- |
| 变更文件仅限允许范围 | 通过 | `git diff --name-only` 仅 4 个文件，全部命中 plan.json `allowed_files` |
| 未修改其它源文件 | 通过 | `git status --porcelain` 仅 4 个 `.go` 文件改动；`artifacts/`、`.ariadne/`、`.claude/`、`.codex/`、`.trae/` 为工作流产物目录，非源码 |
| go.mod 未改动、未新增依赖 | 通过 | `go.mod` 仍为 `module github.com/google/go-cmp` + `go 1.13`，无 `require` |
| 未引入真实外部服务 | 通过 | 变更文件内无 `http.*`、`net.Dial`、`os/exec`、`Listen` 等调用；`util_test.go` 中的 `net/netip` 为既有 EquateComparable 用例（仅值类型，无网络 I/O） |

变更文件清单（全部命中允许范围）：
- `cmp/cmpopts/sort.go`
- `cmp/cmpopts/util_test.go`
- `cmp/internal/function/func.go`
- `cmp/internal/function/func_test.go`

结论：规则门禁通过。

## 2. 回归测试三项核心确认（REQ-11 / ACC-9）

### 2.1 SortSlices 与 SortMaps 分别接受 int 比较器

- **SortSlices（int 比较器）**：
  - `cmp/cmpopts/util_test.go:157` `SortSlices(func(x, y int) int { return x - y })`，`wantEqual: true`；
  - `:171` MyInt 不可赋值给 int 的 int compare 用例，`wantEqual: false`；
  - `:185`/`:208`/`:229` float64 用 `compareFloat64`（显式 NaN 顺序）覆盖 int 比较器 + NaN；
  - `:1367` TestPanic `SortSlices(strings.Compare)`（`func(string,string) int`）合法不再 panic。
- **SortMaps（int 比较器）**：
  - `cmp/cmpopts/util_test.go:274` `SortMaps(func(x, y time.Time) int { return x.Compare(y) })`，`wantEqual: true`；
  - `:304` MyTime 不可赋值给 time.Time 的 int compare 用例，`wantEqual: false`；
  - `:330`/`:383` map[int]string 用 int 三路比较（含 cmp.Comparer 等价键），`wantEqual: false` / `true`；
  - `:474-475` EquateEmpty+SortSlices+SortMaps 组合中 `SortMaps(func(x, y time.Time) int { return x.Compare(y) })`；
  - `:1395` TestPanic `SortMaps(strings.Compare)`（`func(string,string) int`）合法不再 panic。
- `cmp/internal/function/func_test.go:61-67` `TestIsType` 覆盖 `Compare`（`func(T,T) int`）识别，含 `strings.Compare`、参数类型不一致（`CompareMismatched`）、变参（`Variadic`）。

结论：int 比较器在 SortSlices 与 SortMaps 上均有正向排序用例 + 类型识别用例覆盖。

### 2.2 旧 bool less 用法保持覆盖

- **SortSlices（旧 bool less）**：`util_test.go:150` `SortSlices(func(x, y int) bool { return x < y })`、`:164` MyInt bool less、`:164` 前 float64 bool less、`:1362` TestPanic bool less 合法。
- **SortMaps（旧 bool less）**：`util_test.go:259`/`:289` `SortMaps(func(x, y time.Time) bool { return x.Before(y) })`、`:355`/`:415`/`:424` map[int]string bool less、`:1390` TestPanic bool less 合法。

结论：全部旧 `func(T,T) bool` less 用例保留，未破坏向后兼容。

### 2.3 非法签名行为覆盖

- `util_test.go:1372` `SortSlices(func(x, y int) string)` → panic `invalid less or compare function`；
- `:1400` `SortMaps(func(x, y int) string)` → panic `invalid less or compare function`；
- 类型化 nil：SortSlices 与 SortMaps 均分别覆盖 bool-nil 与 int-nil（`vf.IsNil()` 拒绝）；
- `func_test.go` `TestIsType`：`CompareMismatched`（`func(int,string) int`）、`Variadic`（`func(...int) int`）、`CompareNotLess`/`LessNotCompare` 均验证严格类型判定。

结论：非法签名（非 bool/int 返回、参数类型不一致、变参）与类型化 nil 均被拒绝，panic 文案为 `invalid less or compare function`。

## 3. 未跳过旧用例、未放松既有断言

- 全仓 `cmp/` 下 `t.Skip|t.Skipf|t.SkipNow` 均无匹配（仅 `t.Run` 子测试名），确认未跳过旧用例。
- 既有断言复核：
  - 既有 `wantEqual` 全部保留原值（bool less 各用例仍为 true/false 不变），仅 reason 文案补充说明；
  - `strings.Compare` 由"非法 panic"改为"合法 compare"是**行为变更**（新特性支持 `func(T,T) int`），非放松——plan.json 明示"`strings.Compare` 变为合法 compare 不再 panic"；
  - panic 文案由 `invalid less function` 统一为 `invalid less or compare function`（与实现代码同步），TestPanic 断言同步更新，未删除失败用例、未降低断言。
- 结论：无跳过、无放松断言。

## 4. 未引入真实外部服务

- 变更文件仅使用标准库（`reflect`、`sort`、`strings`、`math`、`time`、`testing`）与本地内存数据。
- 无 `net.Dial`、`http.Client`、`os/exec`、`Listen`、`localhost`、`127.0.0.1` 等网络/外部进程调用。
- `util_test.go` 的 `net/netip` 为既有 EquateComparable 用例（`:854` 起），仅构造 `netip.Addr` 值，无网络 I/O，非本轮新增。

结论：未引入真实外部服务。

## 5. 结论

- 规则门禁：通过。
- 三项核心确认（int 比较器 / 旧 bool less / 非法签名与类型化 nil）在 SortSlices 与 SortMaps 上分别覆盖。
- 未跳过旧用例、未放松既有断言、未引入真实外部服务。
- go.mod 未改动（go 1.13）、无新依赖；单元测试全量通过（`go test -count=1 ./...` 退出码 0，见 unit-test/attempts/0004）。
