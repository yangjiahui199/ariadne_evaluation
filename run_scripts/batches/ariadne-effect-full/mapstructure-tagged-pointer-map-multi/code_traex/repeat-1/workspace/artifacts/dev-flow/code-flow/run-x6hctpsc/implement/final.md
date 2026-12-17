完成。

本轮 implement 阶段核验结果：

- 前置状态确认：prepare 安装成功（`cli.snapshot_supported=true`），requirement-plans 主计划 `result.json` 为 `succeeded`。
- 上游有效计划已将 task#5 记录为 `REQ-ACCEPT-011`/`AC-013`/`TODO-IMPL-008`（补充验收信息：单一结构同时含 `,squash` 容器、自定义标签内部配置对象、不应递归展平的时间与标量指针），并失效 `implement`/`ci_test`。
- 按计划实现 `TODO-IMPL-008`：在 `mapstructure_test.go` 新增 `CombinedConfig`/`CombinedConfigSquash`/`CombinedConfigInner` 与 `TestDecode_TaggedPointerStructToMap_Combined`，断言 squash 展平键并入外层、自定义标签（json）对象递归成嵌套 map、`*time.Time`/`*int` 保持原值且互不干扰；`mapstructure.go` 无需改动（`structHasTag` 判定 + `!v.IsNil()` 守卫已满足边界）。
- 验证：`go test -count=1 ./...` 退出码 0；重算三组快照并更新 `source.json`/`implementation.json`/`gate.json`/`changes.diff`/`changes.jsonl`，四项实现门禁全部 passed。
- 已原子写入固定结果文件 `artifacts/dev-flow/implementations/result.json` 为 `{"conclusion": "succeeded"}`。