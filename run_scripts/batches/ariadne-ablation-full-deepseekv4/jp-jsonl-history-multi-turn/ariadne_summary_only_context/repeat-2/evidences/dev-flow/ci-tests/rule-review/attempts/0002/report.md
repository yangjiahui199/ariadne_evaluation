# 规则 Review：--jsonl + --on-error=stop|skip 实现本地核验

- 计划：`jp-jsonl-mode-v1`（artifacts/dev-flow/requirement-plans/plan.json）
- 基线提交：`a08fd1940b18b5116119f75ea99ca5bcb1da0383`
- 基线（review 基线）：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（worktree/baseline.json）
- 当前 review 快照：`10fe16f8c4281224878faffae347d103bffc190cb13ab4085a768d9732c36615`（111 entries，实现记录 13:15:58Z 生成，覆盖当前工作树）
- 当前 source 快照：`bb5a599372d47c5ecbca09d47149f6d73ae7a8aa56786278a5ae64870b0769b1`
- 当前 test 快照：`b61d2930ef7aab64a756844b603834ea20c5fd3c3449a013d5f1713de4caa72b`
- 结论：**PASSED** —— 变更仅落在允许路径，无禁止文件/受保护配置改动；REQ-JSONL-01..18 与 TODO-JSONL-01..14 均有真实代码依据。

## 1. 变更文件（相对基线）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| jp.go | 修改 | 新增 `--jsonl`、`--on-error` 标志；抽取 `getExpression`；新增 `onErrorModeFromString/runJSONL/processJSONL/evaluateJSONL/decodeLine/reportRecordError` 及错误类型/退出码分派 |
| jp_test.go | 新增 | 24 个 Go 单元测试覆盖 JSONL 核心、四类记录级错误、stop/skip 语义、退出码 0/1/2/3 分派与流错误 |
| test/cases/search.bats | 修改 | 追加 `--on-error` 与四类记录级错误/退出码 CLI 用例，保留既有旧模式用例 |

除上述三处外，其余文件与基线一致；新增仅 `jp_test.go` 一项（git 工作树 `M jp.go`、`M test/cases/search.bats`、`?? jp_test.go`，无其他业务文件改动）。

## 2. 约束核验

- **允许路径**：`{jp.go, *_test.go, test/cases/search.bats}` 全部命中 allowed_paths，无越界。✓
- **禁止路径**：`test/compliance/**`、`test/vendor/**`、`scripts/**`、`.ariadne/**`、`.github/**`、`.trae/**`、`.claude/**`、`.codex/**` —— 无任何业务改动（`.ariadne/.trae/.claude/.codex/artifacts` 为流程自身产物，非候选变更）。✓
- **受保护配置**：`go.mod`、`go.sum`、`Makefile` 均未修改（git 状态无此三项；sha256 与基线一致）。✓
- **无残留**：无冲突标记、无占位实现、无 TODO/FIXME 残留。✓

## 3. 需求 → 代码映射核验

| 需求 | 代码依据 | 结论 |
| --- | --- | --- |
| REQ-JSONL-01 `--jsonl` 开关 | jp.go:47-50 注册 BoolFlag；jp.go:163-165 分流 `runJSONL` | ✓ |
| REQ-JSONL-02 逐行读取 stdin/-f | jp.go:222-232 选源；jp.go:279-283 `bufio.Scanner` 逐行 | ✓ |
| REQ-JSONL-03 紧凑输出含 null | jp.go:308-322 `json.Marshal` + 每行 `\n` | ✓ |
| REQ-JSONL-04 空白行跳过但计数 | jp.go:283 `lineNo++`；288-290 TrimSpace 为空 continue | ✓ |
| REQ-JSONL-05 LF/CRLF/末行无换行 | jp.go:283-287 ScanLines + `TrimSuffix(line,"\r")` | ✓ |
| REQ-JSONL-06 空输入退出 0 | jp.go:329-335 无 token → nil → runJSONL 返回 0 | ✓ |
| REQ-JSONL-07 表达式只编译一次 | jp.go:259-265 `processJSONL` 读取前 `jmespath.Compile` 一次复用 | ✓ |
| REQ-JSONL-08 stdin 流式即时输出 | jp.go:323-327 每条结果写完即对实现 `Flush()` 的 writer Flush | ✓ |
| REQ-JSONL-09 坏 JSON 记录级错误 | jp.go:344-346 `dec.Decode(&doc)` 失败报物理行号 | ✓ |
| REQ-JSONL-10 保留旧模式 + 回归 | jp.go 旧单文档分支未改；jp_test.go + search.bats 覆盖新旧行为 | ✓ |
| REQ-JSONL-11 `--on-error` 校验 | jp.go:51-55 注册 StringFlag(默认 stop)；101-109 校验；218-221 非法取值退出 1 | ✓ |
| REQ-JSONL-12 同一行多 JSON 值 | jp.go:347-349 第二次 `Decode` 成功 → "multiple JSON values" | ✓ |
| REQ-JSONL-13 尾随垃圾 | jp.go:350-351 第二次 `Decode` 非 EOF → "trailing garbage" | ✓ |
| REQ-JSONL-14 单条求值错误 | jp.go:299-307 `compiled.Search(doc)` 运行期错误报物理行号 | ✓ |
| REQ-JSONL-15 stop 语义 | jp.go:292-297 + 358-360 首个记录错误 `reportRecordError` 返回 true → 立即返回 | ✓ |
| REQ-JSONL-16 skip 语义 | jp.go:292-297 continue 继续；332-334 出现过错误返回 sentinel recordError | ✓ |
| REQ-JSONL-17 流错误退出 3 | jp.go:317-326 写/刷失败、329-331 读失败 → streamError；runJSONL 246-247 映射 3 | ✓ |
| REQ-JSONL-18 退出码契约 | jp.go:130-141 `jsonlExitCode`（0/2/3/1）；runJSONL 236-253 接线 | ✓ |

## 4. TODO 状态核验

TODO-JSONL-01..14 在 implementation.json 中均为 `implemented`，且与当前源码一一对应（`--jsonl`/`--on-error` 标志、行读取器、编译一次、逐行求值输出、四类记录级错误分类、stop/skip、流错误退出 3、退出码分派、回归测试）。无孤立/未实现 TODO。

## 5. 非阻断注意项

1. `bufio.Scanner` 默认单行上限 64KB：超过 64KB 的超长 JSON 行会经 `scanner.Err()`（`bufio.ErrTooLong`）归为 streamError（退出 3）而非记录级错误（退出 2）。不在本轮四类记录级错误与验收范围内，属既有边界行为。
2. `evaluateJSONL` 对 `json.Marshal(result)` 失败也记为 recordError（第 5 类，`Error marshalling result to JSON`）。JSON 解析得到的值理论上总能 Marshal，实际不可达；不影响四类记录级错误验收。
3. skip 模式结束时返回的 sentinel recordError（"one or more records had errors"）不再向 stderr 打印（各条错误已由 `reportRecordError` 逐条打印），仅用于退出码 2，符合注释与验收。
4. `runJSONL` 错误路径上的 `out.Flush()` 返回值未检查（`evaluateJSONL` 已逐条 Flush，属冗余防御），与旧 review 结论一致，不影响验收。

## 6. 本地验证命令记录

- `go test -count=1 ./...` → exit 0（24 个用例全部通过）
- `go test -count=1 -coverprofile=coverage.out ./...` → exit 0，语句覆盖率 38.9%
- `go build -o jp .` + `test/vendor/bats/libexec/bats test/cases` → exit 0，29 项（28 ok + 1 skip；skip 为既有用例“大数科学计数法”）
