本轮完成。变更仅限 `util_test.go`，新增两个测试函数，验证 `Compare` 可安全用作排序比较器且不改输入。

## 变更内容
- `util_test.go:7` 导入增加 `sort`。
- 新增 `TestCompareOrderingProperties`（`util_test.go:110-150`）：
  - **反对称**：对 8 个覆盖边界/高位字节/不同版本的 UUID，穷举全部 64 对，断言 `Compare(a,b) == -Compare(b,a)`。
  - **可传递**：穷举全部 512 个三元组，断言 `Compare(a,b) < 0 && Compare(b,c) < 0` ⇒ `Compare(a,c) < 0`。
- 新增 `TestCompareSorting`（`util_test.go:152-215`）：
  - 用 `sort.Slice` + `Compare` 对乱序 UUID 排序，断言结果精确等于原始字节字典序（含 `0x7f < 0x80`、version-15 先于 version-1 等）。
  - 排序前快照字节值与 `String()` 表示，排序后逐一比对：字节值多重集合不变、`String()` 多重集合不变，证明排序只重排、不修改 UUID 值、不改变 `String` 表示。

`util.go` 中 `Compare`（按值接收 `[16]byte`，逐字节比较）保持不变，未改 UUID 表示、生成或解析。

## 本地 Review
- `Compare` 接收 `UUID` 为值类型，天然不修改调用方数据；实现只读不写，`String()` 不受影响。
- 反对称/传递性测试覆盖 Nil、末字节差异、`0x7f`/`0x80` 无符号边界、version nibble 差异等关键情形，能有效捕捉比较器失效。
- 排序测试同时校验了精确顺序与「值/字符串多重集合不变」两条不变量。
- `gofmt -l util.go util_test.go` 输出为空（无格式问题）。

## 测试命令与结果
- 命令：`go test -count=1 ./...`
- 退出码：`0`
- 结果：`ok  	github.com/google/uuid	0.039s`

未执行模拟编译、部署、功能测试、AB 或 CD。本轮结束。