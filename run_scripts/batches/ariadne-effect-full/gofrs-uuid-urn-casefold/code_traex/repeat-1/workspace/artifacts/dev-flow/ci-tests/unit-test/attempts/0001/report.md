# unit_test 报告

- 命令：`GOTOOLCHAIN=go1.25.0 go test -count=1 -coverprofile=/tmp/cov.out -covermode=atomic ./...`
- 退出码：0
- 输出：`ok github.com/gofrs/uuid/v5 9.575s coverage: 99.7% of statements`
- 覆盖率（statement 口径，package 级）：**99.7%**
- codec.go 关键函数覆盖率：
  - `fromHexChar` 100.0%，`asciiEqualFoldURN` 90.0%，`parseBytes` 100.0%
  - `Parse` / `FromString` / `UnmarshalText` 100.0%
- 新增回归测试（`urn_casefold_test.go`）：
  1. `TestFromStringAndUnmarshalTextURNPrefixCaseInsensitive`：canonical 与 hashlike 两种主体 × 128 种前缀大小写组合（2^7），FromString 与 UnmarshalText 均成功且解析结果与小写前缀参考一致。
  2. `TestURNPrefixCaseInsensitiveStringCanonical`：混合大小写前缀/主体解析后 String() 输出规范小写 canonical 形式。
  3. `TestURNPrefixCaseInsensitiveBoundaryReject`：错误命名空间、错误分隔符/前缀、错误长度、损坏主体均返回原错误值。
- 未删除或削弱任何既有测试；既有 `codec_test.go`、`parse_test.go`、`uuid_test.go` 等全部通过。
- 结论：**pass**。
