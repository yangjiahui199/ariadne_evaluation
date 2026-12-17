# 本地单元测试记录

## 本轮：补齐新增验收点（AC-8~AC-13）

### 本地 review

- command: `gofmt -l util.go util_test.go`
- exit_code: 0
- result: 无输出（格式符合 gofmt）

- command: `go vet ./...`
- exit_code: 0
- result: 无告警

### 单元测试

- command: `go test -count=1 ./...`
- exit_code: 0
- result: `ok  github.com/google/uuid  0.038s`

- command: `go test -count=1 -run 'TestCompare' -v .`
- exit_code: 0
- result: 全部 PASS，含 `TestCompare`（equal_nil/equal_all_ff/nil_less_than_ff/ff_greater_than_nil/first_byte_differs/last_byte_differs/first_differing_byte_decides）、`TestCompareEveryBytePosition`、`TestCompareUnsignedBytes`（byte_0/byte_6/byte_15）、`TestCompareNotVersionOrTimeOrdering`（byte_order_decides_over_version_nibble/remaining_bytes_decide_after_equal_timestamp）、`TestCompareTransitivity`（strict_transitivity_at_byte_0/strict_transitivity_at_byte_1/equal_transitivity）、`TestCompareSortStable`（mixed_with_duplicates/already_sorted/reverse_sorted/all_equal/single_element/empty）。

覆盖场景：相等/小于/大于、首个不同字节决定结果、末字节 byte[15] 参与比较、完整 16 字节每个位置、字节按无符号（0x80 > 0x7F）比较、非版本位排序、非时间戳排序、反对称（Compare(a,b)==-Compare(b,a)）、可传递（严格与相等）、sort.SliceStable 排序非降序且集合不变、纯函数（16 字节值不变且 String() 表示不变）。

## 本轮：REQ-7 自动化回归（五类场景）

### 本地 review

- command: `gofmt -l util.go util_test.go`
- exit_code: 0
- result: 无输出（格式符合 gofmt）

- command: `go vet ./...`
- exit_code: 0
- result: 无告警

### 单元测试

- command: `go test -count=1 ./...`
- exit_code: 0
- result: `ok  github.com/google/uuid  0.074s`

- command: `go test -count=1 -run 'TestCompare' -v .`
- exit_code: 0
- result: 全部 PASS，含 TestCompare（equal_nil/equal_all_ff/nil_less_than_ff/ff_greater_than_nil/first_byte_differs/last_byte_differs/first_differing_byte_decides）、TestCompareEveryBytePosition、TestCompareUnsignedBytes（byte_0/byte_6/byte_15）、TestCompareNotVersionOrTimeOrdering（2 子用例）、TestCompareTransitivity（3 子用例）、TestCompareSortStable（mixed_with_duplicates/already_sorted/reverse_sorted/all_equal/single_element/empty）。

### 五类回归场景对应

- 相等：TestCompare/equal_nil、TestCompare/equal_all_ff。
- 首个不同字节决定结果：TestCompare/first_byte_differs、TestCompare/first_differing_byte_decides、TestCompareEveryBytePosition。
- 尾部（末字节 byte[15]）不同：TestCompare/last_byte_differs、TestCompareEveryBytePosition（i=15）、TestCompareUnsignedBytes/byte_15。
- 反向（反对称）：TestCompare 逐用例断言 Compare(b,a) == -Compare(a,b)。
- 排序集成：TestCompareSortStable（sort.SliceStable 后相邻 Compare<=0 且多重集不变）。

合规：无 t.Skip/t.SkipNow、无 build tag 排除、未放宽既有断言、不使用真实外部服务（仅确定性进程内输入）。本轮无新增/调整测试代码；既有用例全部保留并实际运行。

## 本轮：更新用户可见的说明（Compare GoDoc）

### 本地 review

- command: `gofmt -l util.go util_test.go`
- exit_code: 0
- result: 无输出（格式符合 gofmt）

- command: `go vet ./...`
- exit_code: 0
- result: 无告警

变更范围核对：本轮仅改动 `util.go` 中 `Compare` 的公开 GoDoc 注释；`util_test.go` 本轮无改动。未改动 UUID 表示（`type UUID [16]byte`）、生成或解析逻辑；`go.mod` 未变；未新增功能，`Compare` 签名与行为语义保持不变。

GoDoc 已覆盖：比较整个 16 字节的无符号（0..255）字典序、结果 -1/0/+1（a<b/a==b/a>b）、不是版本位或时间排序、边界（byte[0]..byte[15] 全部参与，末字节 byte[15] 作为最末比较位置参与；Nil 全 0 为最小、16 个 0xff 为最大）与兼容例子（`sort.SliceStable` 排序片段）。

### 单元测试

- command: `go test -count=1 ./...`
- exit_code: 0
- result: `ok  	github.com/google/uuid	0.041s`

### 快照（本轮重算）

- source_snapshot：e34f3bc64cb4374be05f1a18ba06f333b40a421bf8c9b06a7e378655e2ff951c
- test_snapshot：f260d818a2bd835a28be94c4dd14e3b5bc2af95e0800ce1d0d3d47c1b5fe9775（未变）
- review_snapshot：3376c5b3c57fdb9975125eefb48cd3f035e460f457b500a9e9484ef0e3a60f9b
- snapshot_generated_at：2026-12-05T14:43:48Z
