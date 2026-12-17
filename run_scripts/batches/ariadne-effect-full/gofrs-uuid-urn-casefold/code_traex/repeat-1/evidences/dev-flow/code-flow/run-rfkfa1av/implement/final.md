完成。

implement 阶段已实际完成并核验通过，固定结果文件已发布：

`artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`

## 实现内容

**生产代码（仅 `codec.go`）**
- 新增 `asciiEqualFoldURN` 辅助函数：对 9 字节前缀做 ASCII 大小写不敏感比较，冒号分隔符仍严格匹配。
- `parseBytes` 的 `case 41, 45` 分支由 `string(b[:9]) != "urn:uuid:"` 改为 `!asciiEqualFoldURN(b[:9])`，其余长度/主体解析逻辑不变。

**新增回归测试（`urn_casefold_test.go`）**
- 穷举 `urn:uuid:` 7 个字母位的全部 2^7=128 种大小写组合 × canonical/hashlike 两种主体，验证 `FromString` 与 `UnmarshalText` 均接受且结果与小写前缀一致。
- `String()` 规范小写输出不受输入前缀/主体大小写影响。
- 边界拒绝：错误命名空间、错误分隔符、错误长度、损坏主体仍返回原错误（`ErrInvalidURNPrefix`/`ErrIncorrectLength`/`ErrInvalidFormat`）。

## 本地验证（均退出码 0）

- `GOTOOLCHAIN=go1.25.0 go test -count=1 ./...` → ok
- `GOTOOLCHAIN=go1.25.0 go build ./...` → ok
- `GOTOOLCHAIN=go1.25.0 go test -count=1 -run 'FromString|Unmarshal|Parse' .` → ok
- 附带 `go vet ./...`、`gofmt -l` 均通过

## 门禁与快照

review 基线对比（改动前 `8bdf5d2b…` 22 项 → 改动后 `5b387854…` 23 项）：`added=[urn_casefold_test.go]`、`removed=[]`、`changed=[codec.go]`，符合「仅 codec.go + *_test.go」范围约束。

四项实现门禁全部 passed（`todos_implemented` / `diff_valid` / `scope_valid` / `snapshot_recorded`），业务产物已落盘至 `artifacts/dev-flow/implementations/`（`input.json`、`implementation.json`、`source.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`logs/`）与 `artifacts/dev-flow/worktree/`（`scope.json`、`baseline.json`）。CI/AB/CD 属后续节点，未在本阶段标记完成。