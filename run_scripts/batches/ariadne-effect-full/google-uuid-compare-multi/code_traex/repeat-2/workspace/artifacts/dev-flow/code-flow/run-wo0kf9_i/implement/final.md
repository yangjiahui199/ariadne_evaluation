完成。

已在 `util.go` 新增包级 `func Compare(a, b UUID) int`（用 `bytes.Compare(a[:], b[:])` 实现逐字节字典序比较），新增 `util_test.go` 覆盖相等/小于/大于及 `Nil` vs `Max`、首/末字节边界，并断言反向比较取反。

本地核验结果：
- `gofmt -l util.go util_test.go`：无输出，退出码 0
- `go test -count=1 ./...`：`ok github.com/google/uuid 0.043s`，退出码 0（命令、退出码、结果已保存到 `artifacts/dev-flow/implementations/logs/ut-compare.log`）
- 变更仅 `util.go`（修改）与 `util_test.go`（新增），未触碰任何受保护文件，未改 UUID 表示/生成/解析

已更新实现主记录、源码快照（source/test/review）、门禁、diff、change 记录与 scope（加入 `util_test.go`），并发布固定门禁结果 `artifacts/dev-flow/implementations/result.json` 为 `{"conclusion": "succeeded"}`。