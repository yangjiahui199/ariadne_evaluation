完成本轮。仅更新 `util.go` 中 `Compare` 的公开 GoDoc，未新增任何功能或改动实现。

## 变更内容

**`util.go`** — 扩展 `Compare` 的公开 GoDoc，明确：

- **比较整个 16 字节**：从 byte 0 到 byte 15，逐字节按**无符号**字典序比较；首个不同字节决定结果，第 16 字节（末字节）参与比较。
- **返回值**：相等 `0`、小于 `-1`、大于 `+1`。
- **非时间顺序**：纯字节序，不解释 version / variant / timestamp 字段，因此不是时间排序。
- **兼容例子**：`sort.Slice(uuids, func(i, j int) bool { return Compare(uuids[i], uuids[j]) < 0 })`。
- **边界**：零 UUID（16×`0x00`）小于任何其他 UUID；其最大相反上界为 16×`0xff`。

`go doc . Compare` 已正确渲染上述内容（见上方输出）。

## 本地 review

- 仅改动 `util.go` 的文档注释（实现 `bytes.Compare` 一行未变）。
- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- `go vet ./...` 通过，退出码 0。

## 测试结果

命令：`go test -count=1 ./...`

```
ok  	github.com/google/uuid	0.037s
```

退出码：`0`。

仅执行了 review 与单元测试，未执行模拟编译、部署、功能测试、AB 或 CD。