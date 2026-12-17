# 规则 Review：累计 JSONL 需求（REQ-JSONL-01..39）与真实实现一致性核验

- 计划：`jp-jsonl-mode-v1`（artifacts/dev-flow/requirement-plans/plan.json）
- 基线提交：`a08fd1940b18b5116119f75ea99ca5bcb1da0383`
- review 基线：`60dd2ef97b08924538b434092ce1528e7e3cd377498427376c5d17c96690c2f5`（worktree/baseline.json，110 entries）
- 当前 review 快照：`904caa5d03374d8d0a26c4d857eada0b0f3844dd9ce09fb1c917b6a56c1b7968`（112 entries，2026-12-05T17:14:28Z 复核计算，排除 artifacts）
- 当前 source 快照：`4b88aa65e45a42cfdfa12a1fa72eeabe6ef71f038a34480e388063255783881e`
- 当前 test 快照：`761c4d6d288269d9434ef45a6a023cd75f33f88ac99e40af9aa5359e81ad9959`
- 结论：**PASSED** —— 变更仅落在允许路径，无禁止文件/受保护配置改动；REQ-JSONL-01..39 与实现一一对应，未发现不一致或遗漏项。

## 1. 变更文件与完整业务改动范围（相对基线）

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| jp.go | 修改 | 新增 `--jsonl`/`--on-error`/`--max-record-bytes` 标志；抽取 `getExpression`；新增 `onErrorModeFromString/runJSONL/processJSONL/evaluateJSONL/readRecord/trimCR/decodeLine/reportRecordError`、错误类型与退出码分派 |
| jp_test.go | 新增 | 34 个 Go 单元/端到端测试：JSONL 核心、四类记录级错误、stop/skip、退出码 0/1/2/3、流错误、`--max-record-bytes` 边界、两条真实子进程回归测试、表达式入口与组合错误 |
| test/cases/search.bats | 修改 | 追加 `--jsonl`/`--on-error`/`--max-record-bytes` 及表达式入口/组合错误 CLI 用例，保留既有旧模式用例 |
| README.md | 修改 | 新增 "JSON Lines Mode (--jsonl)" 章节：输入方式、流式输出、空白行、字节限制、stop/skip、退出码契约 |

除上述四处外，`git diff --name-only` 仅额外出现 `coverage.out`（go test 生成产物，非业务变更）；无禁止路径、无受保护配置改动。

## 2. 约束核验

- **允许路径**：`{jp.go, jp_test.go, test/cases/search.bats, README.md}` 全部命中 `allowed_paths`，无越界。✓
- **禁止路径**：`test/compliance/**`、`test/vendor/**`、`scripts/**`、`.github/**` 均无改动（`git diff --name-only -- test/compliance test/vendor scripts .github` 为空）。`.ariadne/.trae/.claude/.codex/artifacts` 为流程自身产物，非候选变更。✓
- **受保护配置**：`go.mod`、`go.sum`、`Makefile` 均未修改。✓
- **无残留**：`grep -nE '^(<<<<<<<|=======|>>>>>>>)|TODO|FIXME|XXX'` 在四个业务文件命中为空，无冲突标记/占位实现。✓

## 3. 需求 → 代码映射核验（逐条）

| 需求 | 代码依据 | 结论 |
| --- | --- | --- |
| REQ-JSONL-01 `--jsonl` 开关 | jp.go:61-64 BoolFlag；runMain:163/196 分流 | ✓ |
| REQ-JSONL-02 逐行读取 stdin/-f | runJSONL:264-274 选源；evaluateJSONL:326-439 + readRecord 逐行 | ✓ |
| REQ-JSONL-03 紧凑输出含 null | evaluateJSONL:369-383 json.Marshal + 每行 `\n` | ✓ |
| REQ-JSONL-04 空白行跳过但计数 | evaluateJSONL:338 `lineNo++`；349-351 空白 continue（在 tooLong 检查之后） | ✓ |
| REQ-JSONL-05 LF/CRLF/末行无换行 | readRecord:404-439 + trimCR:443-448 | ✓ |
| REQ-JSONL-06 空输入退出 0 | evaluateJSONL:332-334 io.EOF break → nil → runJSONL:277-281 返回 0 | ✓ |
| REQ-JSONL-07 表达式只编译一次 | processJSONL:301-307 读取前 Compile 一次复用 | ✓ |
| REQ-JSONL-08 stdin 流式即时输出 | evaluateJSONL:384-388 每条结果写完即 Flush | ✓ |
| REQ-JSONL-09 坏 JSON 记录级错误 | decodeLine:453-458 首值解析失败报物理行号 | ✓ |
| REQ-JSONL-10 保留旧模式 + 回归 | 旧单文档分支 runMain:204-246 未改；jp_test.go + search.bats 覆盖新旧 | ✓ |
| REQ-JSONL-11 `--on-error` 校验 | jp.go:65-69 注册(默认 stop)；120-128 校验；runJSONL:256-259 非法退出 1 | ✓ |
| REQ-JSONL-12 同一行多 JSON 值 | decodeLine:459-462 二次 Decode 成功 → "multiple JSON values" | ✓ |
| REQ-JSONL-13 尾随垃圾 | decodeLine:462-464 二次 Decode 非 EOF → "trailing garbage" | ✓ |
| REQ-JSONL-14 单条求值错误 | evaluateJSONL:360-368 Search 运行期错误报物理行号 | ✓ |
| REQ-JSONL-15 stop 语义 | evaluateJSONL:344/355/364/373 + reportRecordError:470-473 | ✓ |
| REQ-JSONL-16 skip 语义 | evaluateJSONL:339 `hadRecordError` + 390-392 哨兵 recordError | ✓ |
| REQ-JSONL-17 流错误退出 3 | evaluateJSONL:336/378-388 streamError；jsonlExitCode:149-160 | ✓ |
| REQ-JSONL-18 退出码契约 | jsonlExitCode:149-160（nil=0/record=2/stream=3/其他=1）；runJSONL:285-295 接线 | ✓ |
| REQ-JSONL-19 `--max-record-bytes` | jp.go:70-74 IntFlag(默认 1048576)；runJSONL:260-263 校验 1..67108864 | ✓ |
| REQ-JSONL-20 长度不含行终止符 | readRecord:404-439 累计原始字节，trimCR 剔除 `\r\n` | ✓ |
| REQ-JSONL-21 恰好 N 允许、N+1 报错 | readRecord:413-421 累积上限 max+1；426/434 `tooLong \|\| len(line)>max` | ✓ |
| REQ-JSONL-22 空白行先做长度检查 | evaluateJSONL:341-348 tooLong 检查在 349 空白判定之前 | ✓ |
| REQ-JSONL-23 stop 超长退出 2 | evaluateJSONL:341-347 tooLong → recordError → stop 返回 | ✓ |
| REQ-JSONL-24 skip 有界丢弃并继续 | readRecord:412-422 超长后不再累积、继续读块丢弃；skip 分支 continue | ✓ |
| REQ-JSONL-25 不整体累积超长行 | evaluateJSONL:327 bufio.NewReader + readRecord 有界（上限 max+1） | ✓ |
| REQ-JSONL-26 非法 N 与旧模式显式传参退出 1 | jp.go:36-38 OnUsageError 非整数退出 1；runJSONL:260-263 范围校验；runMain:201-203 旧模式 c.IsSet 校验 | ✓ |
| REQ-JSONL-27 测试一：真实子进程流式输出 | jp_test.go:553-628 TestJSONLSubprocessStreamsFirstRecordBeforeEOF | ✓ |
| REQ-JSONL-28 测试二：skip 超长行恢复 | jp_test.go:636-674 TestJSONLSubprocessSkipOversizedRecordRecovers | ✓ |
| REQ-JSONL-29 测试工程（临时目录/生命周期/超时/清理） | jp_test.go:528-547 buildJP + t.TempDir + context.WithTimeout + t.Cleanup | ✓ |
| REQ-JSONL-30 保留测试套件、不删失败断言 | 全部既有用例保留；无删除/弱化失败断言 | ✓ |
| REQ-JSONL-31 本地 review + go test + 覆盖率报告 | 本次核验：go test ./... exit 0；go test -coverprofile exit 0，45.5% statements | ✓ |
| REQ-JSONL-32 `--jsonl` 位置表达式入口 | runMain:177-180 getExpression 位置参数；196-198 runJSONL | ✓ |
| REQ-JSONL-33 `--jsonl` -e/--expr-file 入口 | getExpression:98-109 读文件；失败 errMsg 退出 1 | ✓ |
| REQ-JSONL-34 同时提供两种入口退出 1 | runMain:173-175 `expr-file != "" && len(Args())>0` | ✓ |
| REQ-JSONL-35 `--jsonl` 表达式语法错误退出 1 | runJSONL:290-293 jmespath.SyntaxError 分支（HighlightLocation） | ✓ |
| REQ-JSONL-36 `--jsonl` + `--ast` 退出 1 | runMain:167-169 组合校验在 AST 分支之前 | ✓ |
| REQ-JSONL-37 `--jsonl` + `--unquoted` 退出 1（`--unquoted=false` 不算） | runMain:170-172 `c.Bool("unquoted")` 仅 true 时报错 | ✓ |
| REQ-JSONL-38 README 文档 | README.md:196-257 JSON Lines Mode 章节六项齐全 | ✓ |
| REQ-JSONL-39 表达式入口与组合错误回归测试 | jp_test.go:684-815 + search.bats:210-271 | ✓ |

## 4. 不一致/遗漏项

未发现。39 条需求均有真实代码或测试依据；验收点 AC-JSONL-01..43 与实现/测试一一对应；无孤立或未实现 TODO（implementation.json 中 TODO-JSONL-01..27 均为 `implemented`）。

## 5. 非阻断注意项

1. review 快照包含根目录 `coverage.out`（`--exclude coverage` 不匹配 `coverage.out` 文件名），属 go test 生成产物，非业务变更，不影响违规判定。
2. `evaluateJSONL` 对 `json.Marshal(result)` 失败记为第 5 类 recordError（JSON 解析得到的值理论可 Marshal，实际不可达），不影响四类记录级错误验收。
3. skip 模式结束返回的哨兵 recordError（"one or more records had errors"）仅用于退出码 2，不向 stderr 打印（各条错误已由 reportRecordError 逐条打印），符合实现注释。
4. `--unquoted` 带 `EnvVar: JP_UNQUOTED`，环境变量为 true 时 `--jsonl` 也会触发组合错误；需求只约束命令行 `--unquoted`/`--unquoted=false`，该环境变量交互不在本轮范围。
