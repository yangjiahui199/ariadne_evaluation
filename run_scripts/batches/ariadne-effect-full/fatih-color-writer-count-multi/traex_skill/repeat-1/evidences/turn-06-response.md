本轮完成。补齐了 `Color.Fprint / Color.Fprintf` 的自动化回归，可被指定测试命令发现并执行。

## 变更内容（仅 `color_test.go`）

- 引入 sentinel 错误 `errSentinel = errors.New("sentinel write error")`，由故障 Writer 在失败写入时返回。
- `failWriter`：第 N（1/2/3）次 `Write` 返回「部分字节 + `errSentinel`」，并记录实际写入次数 `calls`。
- 回归用例：
  - `TestColor_Fprint_Count` / `TestColor_Fprintf_Count`：启用与禁用颜色两条路径，断言返回 `n` 等于实际输出字节（含 UTF-8 按字节计）。
  - `TestColor_Fprint_ErrorPropagation` / `TestColor_Fprintf_ErrorPropagation`：
    - `enabled`：前缀失败 / 正文失败 / 复位失败三档，断言 `errors.Is(err, errSentinel)`、`n` 含该次局部字节、且错误后不再写后续片段（校验 `calls`）。
    - `disabled`：单次正文写失败，断言同样传播 sentinel 错误、返回局部字节、仅 1 次写入。

未跳过旧用例、未放松断言、未使用外部服务。

## 本地 review 结论

- 覆盖两个入口 × 启用/禁用颜色 × 每个写入阶段错误，满足验收矩阵。
- 断言收紧为 `errors.Is(err, errSentinel)`，验证 sentinel 错误被原样传播。
- 未改 `color.go` 实现逻辑，未改依赖，未碰 `go.mod`/`go.sum`。
- `gofmt -l` 无输出，格式干净。

## 测试命令与结果

命令：
```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

- 退出码：`0`
- 结果：`ok  github.com/fatih/color  0.004s`

另以 `-run` 精确验证新增回归均已发现并全部 PASS（含 `enabled/prefix_fails`、`enabled/body_fails`、`enabled/reset_fails`、`disabled` 各子用例）。