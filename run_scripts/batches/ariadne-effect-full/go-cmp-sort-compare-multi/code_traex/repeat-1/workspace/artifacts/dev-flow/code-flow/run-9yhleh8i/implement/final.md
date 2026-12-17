完成

本轮 implement 阶段已按 dev_flow/implement 执行完毕，结论已写入固定结果文件 `artifacts/dev-flow/implementations/result.json`，内容为 `{"conclusion": "succeeded"}`。

本轮工作摘要：

- **业务变更（仅文档）**：更新 `cmp/cmpopts/sort.go` 中 `SortSlices` / `SortMaps` 的公开 GoDoc：
  - 两种允许签名 `func(T, T) bool` 与 `func(T, T) int`，明确二者兼容互换、既有 bool 调用方不受影响；
  - 三路比较负值方向改为「任意负值（不保证恰好 -1）=小于、零=相等、正值=大于」；
  - `SortSlices` 稳定性（相等元素保持原始相对顺序、排序作用于副本不改原输入）；
  - `SortMaps` 严格全序要求（不同键不比较相等，否则 panic）；
  - 边界说明（其他签名或类型化 nil 仍 `panic("invalid less function")`）；
  - 两种签名的文档内示例代码块。
  - 未改 `func.go`、未改校验逻辑、未改任何测试文件、未新增功能。

- **review + UT**：本地 review 已保存到 `logs/review.log`；`go test -count=1 ./...` 退出码 0（全包 ok），命令、退出码与结果保存到 `logs/ut.log`。仅执行 review 和 UT，未执行模拟编译/部署/功能测试/AB/CD。

- **快照与门禁**：修改后重算三组快照（source `9edb79ff…`/33、test `d8358543…`/12、review `620c3f13…`/45），保存到 `source.json`；`implementation.json`、`gate.json`、`changes.diff`、`changes.jsonl`、`input.json` 均已更新，四项实现门禁全部 passed。