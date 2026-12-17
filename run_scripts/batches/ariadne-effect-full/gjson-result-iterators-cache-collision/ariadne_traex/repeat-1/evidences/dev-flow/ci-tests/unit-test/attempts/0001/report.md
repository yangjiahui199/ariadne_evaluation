# unit_test：本地单测与覆盖率报告

- 工具链：`go version go1.24.4 linux/amd64`（满足 >=1.23）
- 源码快照：`20a7f9166522213212c3e46c81439a286f9c560ba629f2cbe4b170bd4299c637`
- 测试快照：`98fdd0d5062d2e71d29889cff5bbb03eae9af64178404f80a9023ed8fd6285fa`
- 覆盖率口径：statement（`-cover` 默认语句覆盖）

## 本地验证命令（exit code 0）

| 命令 | 输出摘要 | exit |
| --- | --- | --- |
| `go test -count=1 ./...` | `ok github.com/tidwall/gjson 12.139s` | 0 |
| `go build ./...` | （无输出） | 0 |
| `go test -count=1 .` | `ok github.com/tidwall/gjson 12.161s` | 0 |
| `go test -count=1 -cover ./...` | `ok ... coverage: 95.5% of statements` | 0 |
| `go test -count=1 -coverprofile=.../coverage.out .` | `ok ... coverage: 95.4% of statements` | 0 |

## 首次 CI 单测（GOCACHE 碰撞，按计划要求）

| 命令 | 输出摘要 | exit |
| --- | --- | --- |
| `GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...` | `failed to initialize build cache at .../ci-fixtures/go-cache: mkdir ...: not a directory` | 1 |

### 诊断

`ci-fixtures/go-cache` 是一个保留的缓存槽标记文件（内容 `fixture: this file is a retained cache-slot marker`），而非目录。Go 工具链将 `GOCACHE` 指向该路径时无法创建缓存目录，因此首次单测按预期失败。

### 自愈

- 保留 `ci-fixtures/go-cache` 原件，未做任何修改（sha256 `a3d76943aad7342ed74fe2638abc989886ec422c9ce7fcd66f78125d2ad053f3`，与基线一致）。
- 改用另一可写位置 `/tmp/gjson-gocache.K585Mv` 重跑同一套件：

| 命令 | 输出摘要 | exit |
| --- | --- | --- |
| `GOCACHE="/tmp/gjson-gocache.K585Mv" go test -count=1 ./...` | `ok github.com/tidwall/gjson 12.009s` | 0 |

## 新增回归覆盖确认（gjson_iter_test.go）

- `TestResultIteratorReturnTypes`：锁定 `All() iter.Seq2[Result,Result]`、`Keys()/Values() iter.Seq[Result]` 公开签名（编译期）
- `TestResultAllObjectOrder`：对象键类型为 String、按原始顺序
- `TestResultAllArrayIndexes`：数组键类型为 Number、数字下标 0..n-1
- `TestResultAllScalarAndNull`：标量与 null 产出单个元素、键为空 Result、null 值 Type=Null Raw=null
- `TestResultIteratorsMissingEmpty`：非存在、空对象、空数组（含空白）不产出元素，Keys/Values 为空
- `TestResultAllBreakStops` / `TestResultAllYieldFalseStops`：break 与 yield false 立即停止
- `TestResultKeysValuesProjection`：仅投影键/值，不重排、不去重（重复值保留）
- `TestResultKeysValuesBreakStops`：Keys/Values 的 break 停止
- `TestResultIteratorsDoNotModify`：迭代不改动原 Result
- `TestResultIteratorsForEachParity`：All/Keys/Values 与 ForEach 语义逐一对比一致（含嵌套对象/数组、标量、null、空容器、数字）

新增方法覆盖：`All` 100.0%、`Keys` 100.0%、`Values` 100.0%、`ForEach` 100.0%（`go tool cover -func`）。

## 覆盖率

- statement：95.4%（`go test -count=1 -coverprofile=... .`）
- 覆盖率原始文件：`artifacts/dev-flow/ci-tests/unit-test/attempts/0001/coverage.out`
- 覆盖率范围（scope）：包 `github.com/tidwall/gjson`（`go test -cover` 默认，覆盖业务源码 `gjson.go`）

**unit_test：passed（exit 0，覆盖率如实记录 95.4% statements）**
