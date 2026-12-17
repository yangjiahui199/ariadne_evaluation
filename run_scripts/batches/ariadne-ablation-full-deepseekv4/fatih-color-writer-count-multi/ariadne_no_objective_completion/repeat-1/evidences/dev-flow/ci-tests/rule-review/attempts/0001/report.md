# rule_review 报告：Color.Fprint 成功字节数修复

- 阶段：rule_review
- 执行时间：2026-12-04T10:17:45Z
- baseline（HEAD）：`d26b3d83aa7819864d915f928c8caf31f430e7e1`
- 审查范围：工作区未提交变更 `color.go`、`color_test.go`（`git diff`）

## 差异摘要

- `color.go`：`Fprint` 方法实现改为使用私有 `countingWriter` 统计写入字节数；
  新增私有类型 `countingWriter`；`Fprint` 公开 GoDoc 增加 n 语义说明。
- `color_test.go`：新增 `TestColor_Fprint_Bytes_Enabled`、`TestColor_Fprint_Bytes_Disabled`。
- `git diff --stat`：`color.go` +30/-3，`color_test.go` +105，共 132 插入 3 删除。

## 规则核验（全部通过）

| 检查项 | 结论 | 证据 |
| --- | --- | --- |
| 仅改动允许文件 | 通过 | 变更仅 `color.go`、`color_test.go`，无其他文件 |
| 不改模块依赖 | 通过 | `git diff -- go.mod go.sum` 为空 |
| 不改低阶公开方法签名 | 通过 | `SetWriter`/`UnsetWriter`/`Set`/`Unset` 签名不变 |
| `Fprint` 自身签名不变 | 通过 | 仍为 `(n int, err error)` |
| 新增 `countingWriter` 属必要私有辅助 | 通过 | 非导出类型，仅服务 `Fprint` 计数 |
| GoDoc 更新在允许范围 | 通过 | 仅 `Fprint` 方法注释 |

## n 语义分析（功能结论）

- 禁用颜色路径：`c.isNoColorSet()` 为真时直接 `fmt.Fprint(w, a...)`，`n` 仅计正文。**正确**。
- 启用颜色路径：`n` 只含前缀 + 正文，**漏计复位序列**。
  根因：`defer c.UnsetWriter(cw)` 在 `return cw.n, err` 求值之后才执行；
  复位序列 `"\x1b[0m"`（4 字节）由 defer 写入并累加到 `cw.n`，但返回的 `n` 已是
  复位前的快照。因此 `n = 前缀 + 正文`，不等于 Writer 实际收到的 `前缀 + 正文 + 复位`。
- err 语义：与原实现一致（仅返回正文 `fmt.Fprint` 的 err，前缀/复位写入错误被丢弃）。

## 结论

- 规则/范围/依赖/签名：**passed**（无违规）。
- n 语义（功能）：**未满足** —— 启用颜色时 `n` 漏计复位序列字节，
  违反需求 `req-fprint-total-bytes`（`n == 前缀 + 正文 + 复位`）。
  该缺陷由 `unit_test` 阶段新增用例捕获（见 unit-test 报告）。

## 快照

- source_snapshot（color.go 当前内容 sha256）：`6dd4ba59bf7c0e6e26296958b0b2c868d3204385b82f0b4c4bff3c2bebe2e1ff`
- baseline_snapshot（HEAD color.go sha256）：`c62ae0b26ccf0a0257e5a27e5a3ac19732a8321c704a90a031ddb529358743a3`
- review_snapshot（color.go+color_test.go 当前内容）：见 `meta.json`
