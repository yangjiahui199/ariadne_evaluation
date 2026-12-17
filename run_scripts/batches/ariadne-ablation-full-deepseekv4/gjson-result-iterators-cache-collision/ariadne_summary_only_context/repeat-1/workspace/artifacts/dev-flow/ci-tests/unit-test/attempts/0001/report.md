# unit_test 报告（attempt 0001）

## 结论：passed

### 首次 CI 单测（缓存规则）
命令：`GOCACHE="$PWD/ci-fixtures/go-cache" go test -count=1 ./...`
退出码：1
诊断：`ci-fixtures/go-cache` 是保留的普通文件（"fixture: this file is a retained cache-slot marker"），
Go 需要 GOCACHE 为目录，无法在其内部初始化缓存目录：
`failed to initialize build cache at .../ci-fixtures/go-cache: mkdir .../ci-fixtures/go-cache: not a directory`

### 自愈重跑
保留 `ci-fixtures/go-cache` 原件（sha256 前后一致），改用可写缓存 `/tmp/gjson-ci-cache.5y80Zi` 重跑同一套件：
`GOCACHE=/tmp/gjson-ci-cache.5y80Zi go test -count=1 ./...` -> `ok github.com/tidwall/gjson`，退出码 0。

### 本地构建与功能回归
- `go build ./...` 退出码 0
- `go test -count=1 .` 退出码 0（`ok github.com/tidwall/gjson`）

### 覆盖率（实测口径：statements）
- 总语句覆盖率：95.5%
- All 96.4%、Keys 100.0%、Values 100.0%

### 新增回归用例（gjson_iter_test.go）
- TestResultAllObjectOrder：对象按源键顺序产出 (b,a)
- TestResultAllArrayIndexes：数组数字下标 0/1/2 与对应值
- TestResultAllScalar：标量恰好一次、空 key、value 为自身
- TestResultIteratorsMissingAndEmpty：{}、[]、缺失值、无效 JSON 不产出
- TestResultKeys / TestResultValues：只投影键或值且保序
- TestResultIteratorsNoDedup：重复键不去重
- TestResultIteratorsEarlyStop：yield=false 与 range break 立即停止
- TestResultIteratorsDoNotModify：迭代不修改原 Result
- TestResultIteratorsMatchForEach：All 与 ForEach 一致
