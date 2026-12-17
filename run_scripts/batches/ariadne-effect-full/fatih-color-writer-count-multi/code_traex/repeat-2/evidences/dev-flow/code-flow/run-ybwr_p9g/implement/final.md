完成。

本轮（implement 阶段）已落实当前任务 `req-fprint-fprintf-doc` / `todo-fprint-fprintf-doc`：

- **业务改动**：仅更新 `color.go` 中 `Fprint` 与 `Fprintf` 的公开 GoDoc 注释，补充三点：
  1. 实际字节数（启用 `n == len(prefix)+len(body)+len(reset)`，禁用 `n == len(body)`，按字节计、不按符文/字符数）；
  2. 局部写失败契约（前缀/正文/复位最多三段顺序写入，任一失败立即停止并返回第一处错误与累计 n（含失败片段局部 n），出错后不再写后续片段）；
  3. 兼容性说明与颜色启用/禁用示例（签名与 `fmt.Fprint/fmt.Fprintf` 一致、仅额外写 ANSI 前缀与复位、Windows 用 `colorable.NewColorable()` 包装 `*os.File`）。
- 未改动任何功能、签名、输出字节或依赖；`gofmt` 干净。
- **本地 review + UT**：执行 `env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...`，退出码 `0`，结果 `ok github.com/fatih/color 0.005s`，命令/退出码/结果已保存到 `implementations/logs/`。
- **快照重算**：source `fb79a0b1…`、test `84e13dcc…`（未变）、review `d4b4b7f6…`，已写入 `source.json` 与 `implementation.json`。
- 已更新 `implementation.json`、`gate.json`（四项门禁全 passed）、`changes.jsonl`、`changes.diff`。
- 固定结果文件已原子写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。