# Unit Test — Color.Fprint / Color.Fprintf 累计交付复核（限定 UT 命令）

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

`0`（期望 0）

## 结果

- stdout：`ok  	github.com/fatih/color	0.004s`
- stderr：空

## 回归覆盖情况（全部 PASS）

`go test -v -run` 定向逐项核验（精确匹配 4 个回归函数，17 个子用例全部 PASS）：

- `TestColor_Fprint_BytesCount`（4 子用例）：启用（前缀+正文+复位）、启用多属性多参数、禁用（DisableColor 局部）、禁用（全局 NoColor）——全部 PASS
- `TestColor_Fprintf_BytesCount`（5 子用例）：启用、启用复杂格式串（`"%05.2f %d %s"`）、启用 UTF-8 多字节（按字节不按符文）、禁用（DisableColor）、禁用（全局 NoColor）——全部 PASS
- `TestColor_Fprint_WriteError`（4 子用例）：前缀错、正文错、复位错、禁用正文错——全部 PASS
- `TestColor_Fprintf_WriteError`（4 子用例）：前缀错、正文错、复位错、禁用正文错——全部 PASS

未跳过旧用例（`color_test.go` 无 `t.Skip`）、未放松既有断言（全部严格相等断言）、未使用真实外部服务（仅 `*bytes.Buffer` 与自定义内存 `failWriter`）。

## 覆盖率

- 语句覆盖率：`91.6%`（`go test -cover`：`coverage: 91.6% of statements`；`go tool cover -func` total `91.6%`）
- 关键函数：`Fprint` 100.0%、`Fprintf` 100.0%、`countingWriter.Write` 100.0%
- 阈值：plan.constraints.coverage 无显式行覆盖率阈值要求，如实上报真实覆盖率，coverage_passed=true（91.6% 与既有记录一致）

## 结论

通过。累计交付（`color.go` 的 `Fprint`/`Fprintf` 写入实现 + GoDoc，`color_test.go` 回归）后包编译通过，全部既有与新增用例 PASS，退出码 0。
