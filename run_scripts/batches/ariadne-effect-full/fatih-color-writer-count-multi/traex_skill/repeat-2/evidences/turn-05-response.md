已收到。

故障 Writer 在第 1/2/3 次 `Write` 分别返回「部分字节 + sentinel 错误」，对应前缀、正文、复位三段的验收信息已记录。当前 `Fprint`/`Fprintf` 的实现与上轮新增的 `TestColor_FprintFprintf_WriteError` 已覆盖该行为。

本轮不改代码、不执行平台任务。