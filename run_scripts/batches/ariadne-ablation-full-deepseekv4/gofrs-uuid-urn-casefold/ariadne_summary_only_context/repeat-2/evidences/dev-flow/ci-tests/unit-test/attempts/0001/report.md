# unit_test 报告（attempt 0001）

- 计划：`gofrs-uuid-urn-casefold`
- source_snapshot：`fb5c130c88047645bf0ab3c285f82234d22f77079dfc5cfcf20c35391206768b`
- test_snapshot：`b8a91b5553424295a9efdb1c705c3aa223a454a7228bc31cb7c3f7b82b39d119`

## 命令与退出码

| 命令 | 退出码 |
| --- | --- |
| `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` | 0 |
| `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` | 0 |
| `GOTOOLCHAIN=go1.25.0 go test -count=1 -coverprofile=.../coverage.out ./...` | 0 |

- `go test -count=1 ./...` 输出：`ok  github.com/gofrs/uuid/v5`
- 定向测试输出：`ok  github.com/gofrs/uuid/v5`

## 覆盖率（实测，无阈值）

- 语句覆盖率：**99.7%**（`go test -coverprofile ./...` 实测，`go tool cover -func` 汇总）。
- 任务/计划未指定覆盖率阈值；按真实测量口径记录，不虚构达标。
- `isURNPrefix` 语句覆盖率 90.0%（其 `len(b) < 9` 提前返回分支未被直接调用路径触发，属正常边界防御分支）。

## 结论

真实 UT 全部通过，退出码 0，无失败用例，无删除/降级既有用例。**passed**。
