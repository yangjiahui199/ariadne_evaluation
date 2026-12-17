完成。

本轮 implement 阶段已完成并核验通过：

- **实现依据**：上游 `plan.json` 新增 `req-fprintf-byte-count` 与 `todo-fprintf-bytes-tests`，要求 `Fprintf` 复杂格式与 UTF-8 内容按字节计、保留格式化内容。当前 `color.go` 的 `Fprintf` 已通过 `fmt.Fprintf` 返回值（字节数）+ 前缀/复位长度叠加，代码本身已满足字节计数语义，无需改代码。
- **变更**：在 `color_test.go` 新增 `TestColorFprintfByteCount`，覆盖复杂格式串（多 verb、宽度/精度、`%q/%x/%v`）与 UTF-8 多字节参数（`"世界"`=2 符文/6 字节、`😀`=1 符文/4 字节），断言启用时 `n == len(prefix)+len(body)+len(reset)`、禁用时 `n == len(body)`，并以 `fmt.Sprintf` 字节串校验内容保留。
- **review + UT**：`env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...` 退出码 0，输出 `ok github.com/fatih/color 0.004s`，已保存到 `artifacts/dev-flow/implementations/logs/go-test.out`。
- **快照**：source `be069353…`（未变）、test `74bec787…`、review `12d00462…`，已写入 `source.json` / `implementation.json`；`gate.json` 四项门禁均 passed。
- **固定结果**：`artifacts/dev-flow/implementations/result.json` 已写入 `{"conclusion": "succeeded"}`。