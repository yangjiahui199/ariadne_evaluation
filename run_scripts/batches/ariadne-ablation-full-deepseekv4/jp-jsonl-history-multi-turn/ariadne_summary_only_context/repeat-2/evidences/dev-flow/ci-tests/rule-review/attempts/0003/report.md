# 规则 Review：--jsonl + --on-error=stop|skip + --max-record-bytes 实现本地核验

- 计划：`jp-jsonl-mode-v1`（artifacts/dev-flow/requirement-plans/plan.json）
- 基线提交：`a08fd1940b18b5116119f75ea99ca5bcb1da0383`
- 基线（review 基线）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（worktree/baseline.json）
- 当前 review 快照：`7adb88073f1010b08e3f80094a231b724b3a7d639a0b6a6766e34d8d0ed85dc9`（111 entries，14:41:48Z 复核计算，覆盖当前工作树，排除 artifacts）
- 当前 source 快照：`9a0f0f9ef861d85394fbe4444dcd9a5c498bde295ff223c60c8bf42ea56ec58a`
- 当前 test 快照：`e414d8cff7fa7004eef98377252467bdb26409760ce3c42db826689ea2c50a69`
- 结论：**PASSED** —— 变更仅落在允许路径，无禁止文件/受保护配置改动；REQ-JSONL-01..26 与 TODO-JSONL-01..20 均有真实代码依据。

## 1. 变更文件（相对基线）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| jp.go | 修改 | 新增 `--jsonl`、`--on-error`、`--max-record-bytes` 标志；抽取 `getExpression`；新增 `onErrorModeFromString/runJSONL/processJSONL/evaluateJSONL/readRecord/trimCR/decodeLine/reportRecordError` 及错误类型/退出码分派 |
| jp_test.go | 新增 | 31 个 Go 单元测试覆盖 JSONL 核心、四类记录级错误、stop/skip 语义、退出码 0/1/2/3 分派、流错误与 `--max-record-bytes` 字节边界/有界丢弃 |
| test/cases/search.bats | 修改 | 追加 `--jsonl`/`--on-error`/`--max-record-bytes` 及四类记录级错误/退出码 CLI 用例，保留既有旧模式用例 |

除上述三处外，其余文件与基线一致；新增仅 `jp_test.go` 一项（git 工作树 `M jp.go`、`M test/cases/search.bats`、`?? jp_test.go`，无其他业务文件改动）。

## 2. 约束核验

- **允许路径**：`{jp.go, *_test.go, test/cases/search.bats}` 全部命中 allowed_paths，无越界。✓
- **禁止路径**：`test/compliance/**`、`test/vendor/**`、`scripts/**`、`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**` —— 无任何业务改动（`.ariadne/.trae/.claude/.codex/artifacts` 为流程自身产物，非候选变更）。✓
- **受保护配置**：`go.mod`、`go.sum`、`Makefile` 均未修改（`git diff --name-only -- go.mod go.sum Makefile` 为空）。✓
- **无残留**：无冲突标记、无占位实现、无 TODO/FIXME 残留（grep 命中为空）。✓

## 3. 需求 → 代码映射核验

| 需求 | 代码依据 | 结论 |
| --- | --- | --- |
| REQ-JSONL-01 `--jsonl` 开关 | jp.go:62-64 注册 BoolFlag；jp.go:182-184 `c.Bool("jsonl")` 分流 `runJSONL` | ✓ |
| REQ-JSONL-02 逐行读取 stdin/-f | jp.go:250-260 选源；jp.go:313-380 `evaluateJSONL` + `readRecord` 逐行 | ✓ |
| REQ-JSONL-03 紧凑输出含 null | jp.go:355-374 `json.Marshal` + 每行 `\n` | ✓ |
| REQ-JSONL-04 空白行跳过但计数 | jp.go:324 `lineNo++`；335-337 空白 continue（在 tooLong 检查之后） | ✓ |
| REQ-JSONL-05 LF/CRLF/末行无换行 | jp.go:390-425 `readRecord` + `trimCR`（429-434） | ✓ |
| REQ-JSONL-06 空输入退出 0 | jp.go:318-320 `io.EOF` break → nil → runJSONL 返回 0 | ✓ |
| REQ-JSONL-07 表达式只编译一次 | jp.go:287-293 `processJSONL` 读取前 `jmespath.Compile` 一次复用 | ✓ |
| REQ-JSONL-08 stdin 流式即时输出 | jp.go:370-374 每条结果写完即对实现 `Flush()` 的 writer Flush | ✓ |
| REQ-JSONL-09 坏 JSON 记录级错误 | jp.go:442-444 `dec.Decode(&doc)` 失败报物理行号 | ✓ |
| REQ-JSONL-10 保留旧模式 + 回归 | jp.go 旧单文档分支未改；jp_test.go + search.bats 覆盖新旧行为 | ✓ |
| REQ-JSONL-11 `--on-error` 校验 | jp.go:65-69 注册 StringFlag(默认 stop)；120-128 校验；242-245 非法取值退出 1 | ✓ |
| REQ-JSONL-12 同一行多 JSON 值 | jp.go:445-447 第二次 `Decode` 成功 → "multiple JSON values" | ✓ |
| REQ-JSONL-13 尾随垃圾 | jp.go:448-450 第二次 `Decode` 非 EOF → "trailing garbage" | ✓ |
| REQ-JSONL-14 单条求值错误 | jp.go:346-353 `compiled.Search(doc)` 运行期错误报物理行号 | ✓ |
| REQ-JSONL-15 stop 语义 | jp.go:456-459 `reportRecordError` 返回 true → 立即返回；输出已保留 | ✓ |
| REQ-JSONL-16 skip 语义 | jp.go:330-353 各错误分支 continue；376-378 出现过错误返回哨兵 recordError | ✓ |
| REQ-JSONL-17 流错误退出 3 | jp.go:364-373 写/刷失败、321-323 读失败 → streamError；149-160 `jsonlExitCode` 映射 3 | ✓ |
| REQ-JSONL-18 退出码契约 | jp.go:149-160 `jsonlExitCode`（nil=0/record=2/stream=3/其他=1）；runJSONL 接线 | ✓ |
| REQ-JSONL-19 `--max-record-bytes` 参数 | jp.go:70-74 IntFlag(默认 1048576)；246-249 校验 1..67108864，非法退出 1 | ✓ |
| REQ-JSONL-20 长度不含行终止符 | jp.go:390-425 `readRecord` 累计原始字节，`\n` 与 CRLF 的 `\r`（trimCR）均不计入 | ✓ |
| REQ-JSONL-21 恰好 N 允许、N+1 报错 | jp.go:398-407 累积上限 `maxRecordBytes+1`；412/420 `tooLong \|\| len(line) > maxRecordBytes` | ✓ |
| REQ-JSONL-22 空白行先做长度检查 | jp.go:326-334 tooLong 检查在 335-337 空白判定之前 | ✓ |
| REQ-JSONL-23 stop 超长退出 2 | jp.go:327-333 tooLong → recordError → stop 返回 → runJSONL 映射 2 | ✓ |
| REQ-JSONL-24 skip 有界丢弃并继续 | jp.go:398-407 超长后不再累积、继续读块丢弃；skip 分支 continue 后继续下一条 | ✓ |
| REQ-JSONL-25 不整体累积超长行 | jp.go:313 `bufio.NewReader` + 390-425 `readRecord` 有界（上限 max+1 字节） | ✓ |
| REQ-JSONL-26 非法 N 与旧模式显式传参退出 1 | jp.go:246-249 范围校验；36-38 `OnUsageError` 非整数退出 1；187-189 旧模式 `c.IsSet` 校验 | ✓ |

## 4. TODO 状态核验

TODO-JSONL-01..20 在 implementation.json 中均为 `implemented`，且与当前源码一一对应（`--jsonl`/`--on-error`/`--max-record-bytes` 标志、有界行读取器、编译一次、逐行求值输出、四类记录级错误分类、stop/skip、流错误退出 3、退出码分派、字节边界与有界丢弃、回归测试）。无孤立/未实现 TODO。

## 5. 非阻断注意项

1. 相较 0002 review 使用的 `bufio.Scanner`（单行 64KB 上限，超长归为 streamError/退出 3），本轮已改为 `bufio.Reader` + `readRecord` 有界累积（上限 `maxRecordBytes+1`），超长记录被正确判为记录级错误（退出 2），`bufio.Scanner` 的 64KB 限制问题已消除。
2. `evaluateJSONL` 对 `json.Marshal(result)` 失败也记为 recordError（第 5 类，`Error marshalling result to JSON`）。JSON 解析得到的值理论上总能 Marshal，实际不可达；不影响四类记录级错误验收。
3. skip 模式结束时返回的哨兵 recordError（"one or more records had errors"）不再向 stderr 打印（各条错误已由 `reportRecordError` 逐条打印），仅用于退出码 2，符合注释与验收。
4. `runJSONL` 错误路径上的 `out.Flush()` 返回值未检查（`evaluateJSONL` 已逐条 Flush，属冗余防御），不影响验收。

## 6. 本地验证命令记录

- `go test -count=1 ./...` → exit 0（31 个用例全部通过）
- `go test -count=1 -coverprofile=coverage.out ./...` → exit 0，语句覆盖率 47.2%
- 本轮范围不包含 bats CLI 回归、`go build`、compile/deploy/functional_test 平台阶段（见 result.json 的 not_executed）。
