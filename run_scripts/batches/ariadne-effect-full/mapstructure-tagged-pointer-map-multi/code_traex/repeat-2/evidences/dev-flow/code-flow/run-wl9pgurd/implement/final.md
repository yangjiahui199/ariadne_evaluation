完成。

本轮 implement 阶段已完成并核验通过，固定结果已写入 `artifacts/dev-flow/implementations/result.json`：

```json
{"conclusion": "succeeded"}
```

**本轮实际工作（REQ-12 / TODO-12）**

- 在 `mapstructure_test.go` 新增可被 `go test -count=1 ./...` 发现并运行的回归用例 `TestDecode_FromStructToMap_Regression`（普通 `TestXxx`、无构建标签/参数、无 `t.Skip`），以 `t.Run` 子场景覆盖四类：
  1. `nested-tags`：单层 `TaggedPointer` + 多层 `TaggedPointerDeep` 递归展开为嵌套 map，内部标签决定键；
  2. `squash`：`TaggedPointerSquash` 容器字段展平到外层、带标签指针展开为嵌套 map；
  3. `explicit-tagname`：`NewDecoder` 配 `TagName:"other"`，自定义标签键生效；
  4. `nil-and-time-leaves`：`time.Time`/`*time.Time`/`*string`/`*int`/无标签 `*Basic` 保持叶值、nil 标签指针不展开、nil `,squash` 嵌入指针不 panic。
- 复用既有类型，未改 `mapstructure.go` 与 `README.md`（行为已满足），不跳过旧用例、不放松断言、无网络/外部服务。

**验证结果**

- `go test -count=1 ./...` → 退出码 `0`，`ok github.com/mitchellh/mapstructure`。
- `go test -list 'TestDecode_FromStructToMap_Regression' ./...` 可见并列出该用例。
- 仅执行 review + UT，未做编译/部署/功能测试/AB/CD。

**落盘产物（业务记录）**

- `artifacts/dev-flow/implementations/result.json`（succeeded）
- `input.json`、`implementation.json`（updated，含 REQ-12/TODO-12 证据）、`source.json`（新 test/review 快照）、`gate.json`（四项 passed）、`changes.diff`、`changes.jsonl`（追加 updated 记录）、`logs/review.md`、`logs/go-test.log`（含命令与退出码）。

快照：source `b60fbd5f…`（本轮未变）、test `a8c5184e…`、review `583cdef7…`。