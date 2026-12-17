本轮核验完成，累计 JSONL 需求均与实现一致，未发现回归，无需修复。

## 核验结论（需求 vs 实现）

逐条对照各轮需求，全部通过：

- **R1 基础**：stdin/`-f` 逐行读、按序紧凑输出含 null、空白行跳过但计物理行号、LF/CRLF/末行无换行、空输入退出 0 无输出、表达式只编译一次、流式即时输出、坏 JSON 报错非零停止、旧模式保留。
- **R2 `--on-error`**：默认 stop；坏 JSON/多值/尾随垃圾/求值错误均带物理行号；stop 保留已输出即停退出 2，skip 跳过继续最终退出 2；流错误退出 3；无错 0、非法值 1。
- **R3 `--max-record-bytes`**：默认 1048576、范围 1..67108864；按不含 LF/CRLF 的原始字节计长；N 允许、N+1 报错；空白行先查长度；超长有界丢弃不整条入内存；非法 N 退出 1；旧模式显式传 JSONL 专用 flag 退出 1。
- **R5 表达式入口**：位置参数与 `-e/--expr-file` 各自可用；两者并存退出 1；语法错误退出 1；`--ast` 或实际开启的 `--unquoted` 与 `--jsonl` 组合退出 1；`--unquoted=false` 放行；旧 CLI 行为不变。

## 完整业务改动范围

| 文件 | 内容 |
|---|---|
| `jp.go` | 新增 `--jsonl`/`--on-error`/`--max-record-bytes` 三标志；`runMain` 表达式入口解析与组合校验；`runJSONL`/`processJSONL`/`readLine`/`appendRawLine`/`finishLine`/`stripLineTerminator`/`parseOnError`/`parseMaxRecordBytes`/`jsonlExitCode` 等；旧模式路径保持不变（`git diff`：+305/−9） |
| `jp_test.go` | 进程内单测 33 例（新文件，443 行） |
| `jp_subprocess_test.go` | 子进程集成测试 7 例 + `TestMain` 临时构建二进制（新文件，255 行） |
| `test/cases/jsonl.bats` | bats CLI 回归 23 例（新文件，145 行） |
| `README.md` | 新增「JSON Lines Mode」章节（+56） |

未改动：`test/cases/search.bats`（旧模式 bats）、`test/compliance`（JMESPath 合规集）、旧模式代码路径。

## 实测退出码与输出（已保存 `verify/verify.log`，347 行）

关键场景实测（`verify/verify.sh` 逐条运行真实二进制）：

- 基础/空输入/null/CRLF/末行无换行/文件输入 → **0**
- 坏 JSON（`line 3`）、stop、skip、多值、尾随垃圾、求值错误（`line 2`）、超长 stop、超长 skip 恢复、空白行超长 → **2**
- 非法 `--on-error`、非法 `--max-record-bytes`（0 / 67108865）、旧模式显式传 JSONL flag、位置+`-e` 并存、`--jsonl --ast`、`--jsonl --unquoted`、`--jsonl` 语法错误 → **1**
- `--jsonl --unquoted=false`、`-e` 入口、旧模式 `--unquoted`/`--ast`/`-e`/基本搜索 → **0**

均与预期退出码一致，无偏差。

## 覆盖率与测试命令实测

- `go test ./...` → **ok，退出码 0**（40 个 Go 测试全部通过）。
- `go test -coverprofile=coverage.out ./...` → **ok，退出码 0，实测覆盖率 45.4%（statements）**。关键函数：`readLine`/`appendRawLine`/`finishLine`/`stripLineTerminator`/`parseOnError`/`parseMaxRecordBytes`/`jsonlExitCode` 均 100%，`processJSONL` 88.4%；`main`/`runMain`/`runJSONL` 为 0%（CLI 入口经子进程/bats 端到端覆盖，不计入进程内覆盖率）。
- `make test`（bats 34 例 + JMESPath compliance）→ **退出码 0，全通过**。

## 修复情况

未发现由本轮或前序需求导致的回归，无需改动代码。本轮仅新增 `verify/`（验证脚本与日志）作为证据留存，未触及业务代码。

## 说明

- 本轮未执行 CI 的编译/部署/功能测试阶段，也未执行 AB、CD；未使用参考别名表。