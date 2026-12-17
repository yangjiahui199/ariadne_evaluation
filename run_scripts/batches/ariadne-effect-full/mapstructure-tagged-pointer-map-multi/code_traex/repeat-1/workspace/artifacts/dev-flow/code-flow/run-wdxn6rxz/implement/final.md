完成。

本轮 implement 阶段已执行并核验通过：

- 在 `mapstructure_test.go` 新增可被 `go test -count=1 ./...` 发现并运行的回归测试 `TestDecode_TaggedPointerStructToMap_Regression`，用子测试覆盖四类场景：嵌套标签、squash（值/指针嵌入）、显式 TagName、nil/时间叶值；未跳过/删除旧用例、未放松断言、未使用外部服务。
- 本地 review：本轮仅改 `mapstructure_test.go`（净增约 +135 行），未触碰 `mapstructure.go`、README 与 go.mod/go.sum，反向解码逻辑未动。
- 执行 `go test -count=1 ./...`，退出码 0（`ok github.com/mitchellh/mapstructure`）；`go vet ./...` 退出码 0；新增 5 个子测试全部 PASS。
- 已重算并保存三组快照（source `cb8a7fb5…`、test `67d3321f…`、review `a76e885a…`），更新 `source.json`/`implementation.json`/`gate.json`/`changes.diff`/`changes.jsonl`/`logs/implement.log`。
- 四项实现门禁全部 passed，固定结果文件已写入：
  `artifacts/dev-flow/implementations/result.json` → `{"conclusion": "succeeded"}`