# 规则 Review：--jsonl 实现本地核验

- 计划：`jp-jsonl-mode-v1`（artifacts/dev-flow/requirement-plans/plan.json）
- 基线（review 基线）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（worktree/baseline.json，110 entries）
- 当前 review 快照：`5a35a442afde82e8de183d881820779720154cd99bff87f60d37638be6315ef1`（111 entries）
- 结论：**PASSED** —— 变更仅落在允许路径，无禁止文件/受保护配置改动；REQ-JSONL-01..10 与 TODO-JSONL-01..07 均有真实代码依据。

## 1. 变更文件（相对基线逐项 manifest 比对）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| jp.go | 修改 | 新增 `--jsonl` 标志；抽取 `getExpression`；新增 `runJSONL/processJSONL/evaluateJSONL` |
| jp_test.go | 新增 | 12 个 Go 单元测试覆盖 JSONL 核心逻辑 |
| test/cases/search.bats | 修改 | 追加 8 个 `--jsonl` CLI 用例，保留既有旧模式用例 |

manifest 比对结论：除上述三处外，其余 108 项 sha256 与基线一致；新增仅 `jp_test.go` 一项。

## 2. 约束核验

- **允许路径**：`{jp.go, *_test.go, test/cases/search.bats}` 全部命中 allowed_paths，无越界。✓
- **禁止路径**：`test/compliance/**`、`test/vendor/**`、`scripts/**`、`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**` —— manifest 逐项 sha256 与基线一致，无改动。✓
- **受保护配置**：`go.mod`、`go.sum`、`Makefile` sha256 与基线一致，未改动。✓
- **无残留**：无冲突标记、无占位实现、无 TODO/FIXME 残留。

## 3. 需求 → 代码映射核验

| 需求 | 代码依据 | 结论 |
| --- | --- | --- |
| REQ-JSONL-01 开关 | jp.go:47-50 注册 `--jsonl` BoolFlag；jp.go:103-105 ast 之后分流 `runJSONL` | ✓ |
| REQ-JSONL-02 逐行读取 | jp.go:155-166 `runJSONL` 按 `-f`/stdin 选源；jp.go:197-231 `evaluateJSONL` 用 bufio.Scanner 逐行 | ✓ |
| REQ-JSONL-03 紧凑输出含 null | jp.go:216-225 `json.Marshal` + 每行一条 `\n` | ✓ |
| REQ-JSONL-04 空白行跳过但计数 | jp.go:201 `lineNo++` 每行递增；jp.go:205-207 TrimSpace 为空 `continue` | ✓ |
| REQ-JSONL-05 行结束符 | jp.go:203-204 ScanLines + `TrimSuffix(line, "\r")` 兼容 LF/CRLF/末行无换行 | ✓ |
| REQ-JSONL-06 空输入 | jp.go:232-235 scanner 无 token 返回 nil → 退出码 0 | ✓ |
| REQ-JSONL-07 编译一次 | jp.go:184-190 `processJSONL` 读取前 `jmespath.Compile` 一次并复用 | ✓ |
| REQ-JSONL-08 流式即时输出 | jp.go:226-230 每条结果写完即对实现 `Flush()` 的 writer 调用 Flush | ✓ |
| REQ-JSONL-09 坏 JSON 报错非零停止 | jp.go:209-211 Unmarshal 失败返回含物理行号错误；jp.go:170-177 `runJSONL` 经 errMsg 退出码 1 | ✓ |
| REQ-JSONL-10 保留旧模式并补回归 | jp.go 旧分支未改；jp_test.go 12 用例 + search.bats 8 用例覆盖新旧行为 | ✓ |

## 4. TODO 状态核验

TODO-JSONL-01..07 在 implementation.json 中均为 `implemented`，且与当前源码一一对应（--jsonl 标志、行读取器、编译一次、逐行求值输出、坏 JSON 报错、旧模式保留、回归测试）。无孤立/未实现 TODO。

## 5. 非阻断注意项

1. implement 记录的 `source_snapshot`（`3500cf46…`）与当前源码快照（`532b760f…`）不一致：implement 阶段快照取自中间态（jp.go sha256 `4056e556…`），最终代码 git blob `3476fd9` 与 changes.diff 目标、当前工作树一致（当前 jp.go sha256 `cfac68ee…`）。本次本地验证以当前源码快照为准，不影响结论。
2. `runJSONL` 末尾 `out.Flush()` 返回值未检查（因 `evaluateJSONL` 已逐条 Flush，该调用属冗余防御，不影响验收）。
3. JSON 数值沿用 `encoding/json` 默认 float64 解析（与旧单文档模式一致，属既有行为，不在本轮范围）。

## 6. 本地验证命令记录

- `go test ./...` → exit 0
- `go test -coverprofile=coverage.out ./...` → exit 0，语句覆盖率 20.7%
- `go build -o jp .` + `test/vendor/bats/libexec/bats test/cases` → exit 0，19 项（18 ok + 1 skip）
