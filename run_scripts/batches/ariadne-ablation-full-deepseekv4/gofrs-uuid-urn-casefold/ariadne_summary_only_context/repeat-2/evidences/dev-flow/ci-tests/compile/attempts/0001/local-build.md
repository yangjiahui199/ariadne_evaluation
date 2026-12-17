# 本地构建证据（compile attempt 0001）

任务要求本地构建（local_build_required=true）。

| 命令 | 退出码 | 说明 |
| --- | --- | --- |
| `GOTOOLCHAIN=go1.25.0 go build ./...` | 0 | 无输出，退出码 0 |

执行环境：`go version go1.25.0 linux/amd64`，`GOTOOLCHAIN=go1.25.0` 与本机已装工具链一致。
