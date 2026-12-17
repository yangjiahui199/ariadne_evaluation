完成。本轮将回归断言收紧为精确值，并确认覆盖要求的五类场景。

**本轮变更内容（`util_test.go`）**

- `TestCompareAntisymmetric`（反向）：断言从“仅判断符号”收紧为精确值 —— `Compare(a, b) == -1`、`Compare(b, a) == +1`，不放松断言。
- 其余五类要求的回归均已由既有用例覆盖（本轮核对，未跳过旧用例）：
  - **相等** — `TestCompare/equal`、`TestCompare/nil_equal`，断言精确 `0`。
  - **首个不同字节** — `TestCompare/first_differing_byte_decides`（`a[0] < b[0]` 即使 `a[1] > b[1]` 仍为 `-1`）。
  - **尾部不同** — `TestCompare/last_byte_less`、`TestCompare/last_byte_greater`（第 15 字节作为最末比较位置）。
  - **反向** — `TestCompareAntisymmetric`（精确 `-1` / `+1`）。
  - **排序集成** — `TestCompareAsSortComparator`（`sort.Slice` + `Compare(...) < 0`，断言排序结果为字节字典序）。

以上全部由 `go test -count=1 ./...` 自动发现并运行，无跳过、无外部服务。

**本地 review**

- 用例均直接作用于 16 字节原始表示，精确断言返回值，无放松。
- 未改动 UUID 表示、生成或解析；未引入新依赖。`gofmt` 无差异。

**测试结果**

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.040s
EXIT_CODE=0
```

`Compare` 相关子测试全部 PASS（相等、首个不同字节、尾部不同、反向、排序集成等，见上方 `-v` 输出）。

退出码 0，全部通过。未执行模拟编译、部署、功能测试、AB 或 CD。