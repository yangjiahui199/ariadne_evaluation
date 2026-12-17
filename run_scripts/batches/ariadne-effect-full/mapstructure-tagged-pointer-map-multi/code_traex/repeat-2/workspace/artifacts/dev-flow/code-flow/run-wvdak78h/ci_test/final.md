完成。

本轮为 REQ-14/TODO-14（复核累计交付，review-only）的 ci_test 阶段，已完成并核验通过：

**Review（逐项核对）**
- 变更范围：`git diff` 仅涉及 `README.md`、`mapstructure.go`（struct→map 路径 `decodeMapFromStruct` 及辅助函数 `structHasTag`/`structHasExportedField`）、`mapstructure_test.go` 三个允许文件；`go.mod`/`decode_hooks.go`/`error.go` 及受保护测试文件 sha256 与 baseline 一致，无新增依赖。
- 三类边界与实现一致：nil 指针不展开不 panic（squash 分支解引用前补 `!v.IsNil()` 判空）、无标签叶结构指针不展开、`time.Time`/`*time.Time`/`*string`/`*int` 等叶类型保持叶值。
- 标签名读取 `DecoderConfig.TagName`，无写死默认标签；反向解码路径未改动。
- 回归用例为普通 `TestXxx` 函数，`go test -list` 可见，无 `t.Skip`、无外部服务。
- README 示例与三类边界说明与实现语义一致。
- 重新计算 source/test/review 快照（`b60fbd5fd6…`/`a8c5184e61…`/`8991094fe6…`）与上一轮完全一致，证明本轮未引入任何业务文件改动。

**UT**
- `go test -count=1 ./...` 退出码 0；`--- FAIL` 数量 0、`--- PASS` 数量 139；`TestDecode_FromStructToMap_Regression` 四子场景及 7 个专项用例全部通过；覆盖率 89.5% statements；`go vet ./...` 退出码 0。
- 命令、退出码与结果均已保存（`unit-test/attempts/0006/`，review 证据在 `rule-review/attempts/0006/`）。

**门禁与发布**
- `gate.json` 五项检查：rule_review/unit_test 为 passed，compile/deploy/functional_test/artifact_alignment 因任务范围未要求而 not_run（不构成阻塞）。
- 已更新 `ci.json`、`input.json`、`results.jsonl`，并写入固定最小结果 `artifacts/dev-flow/ci-tests/result.json`：`{"conclusion": "succeeded"}`。

未执行模拟编译、部署、功能测试、AB 或 CD。