完成。

本轮（implement 阶段，TODO-IMP-005 / REQ-DOC-015）已全部完成并核验通过：

- **改动**：仅更新 `cmp/cmpopts/sort.go` 的 `SortSlices`/`SortMaps` 公开 GoDoc（doc 注释，无功能/行为/测试改动）。四种说明已补齐并纠正：两种允许签名 `func(T,T) int`（三路比较）与 `func(T,T) bool`（旧 less）及各自的语义要求（int：Deterministic/Total/Transitive；bool：Deterministic/Irreflexive/Transitive）、int 三路比较任意负值（不限于 -1）即视为小于、SortSlices 相等元素保持相对顺序（稳定）、SortMaps 键比较必须形成严格全序（不同键相等或非严格递增时 panic）；并补充 bool 与 int 两种形态的兼容调用示例。
- **本地 review**：确认本轮相对上一轮仅注释行变化，仅改动 `sort.go`（允许目录内），未触碰 `func.go`、测试文件、`go.mod`/依赖。review 日志已保存。
- **UT**：`go test -count=1 ./...` 退出码 0（命令、退出码与 stdout 已落盘）。
- **快照**：source `bc681f13…`（doc 更新后变化）、test `f0b4cdee…`（未变）、review `3d20a231…`，均已记录。
- **门禁**：`gate.json` 四项均 passed。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。