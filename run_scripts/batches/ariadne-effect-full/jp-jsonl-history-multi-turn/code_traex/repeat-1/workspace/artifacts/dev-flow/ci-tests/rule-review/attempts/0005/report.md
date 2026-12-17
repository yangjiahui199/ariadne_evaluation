# rule_review report (attempt 0005)

## Verdict
passed

## 检查项与结论

| 检查 | 结论 | 依据 |
| --- | --- | --- |
| 允许目录 / 禁止文件 | 通过 | 业务改动仅 jp.go（改）、README.md（改）、jsonl.go（新增）、jsonl_test.go（新增）；受保护路径（.code_flow、artifacts、.trae、.claude、.codex、.dev_sim_data、.git、test/vendor、go.mod、go.sum）均未改动。 |
| 任务规则（本轮范围） | 通过 | 本轮为 --jsonl 表达式入口完善（REQ-022..REQ-029）：位置表达式与 -e/--expr-file 分别可用、双入口/--ast 组合/实际开启 --unquoted 组合/表达式语法错误报用法错误退出 1、--unquoted=false 不算开启；README 明确输入方式/流式输出/空白行/字节长度/stop-skip/退出码；代码与测试无参考别名表内容；不涉及 CI compile/deploy/functional_test 与 AB/CD。 |
| 真实差异核对 | 通过 | 当前 review 快照相对基线 manifest 差异：added=[jsonl.go, jsonl_test.go]，removed=[]，changed=[README.md, jp.go]（其余文件未变）。 |
| gofmt / go vet / go build | 通过 | `gofmt -l jp.go jsonl.go jsonl_test.go` 空输出；`go vet ./...` 通过；`go build ./...` 通过。 |

## 快照
- baseline_snapshot: d523c333836da84c2c77d2784892268f21a01ef01b45f0535c5926d7ddc11c2d (entry_count=105)
- review_snapshot: 0cf92fb3f24e6438fa6b61806a0bcfef39358d495137538e2777b2aa9ac36ff0 (entry_count=107)
- source_snapshot: e2194da28f44a3bee08ea675e79c177efd9a656d8dda61af974558da5efe8e6f（jp.go/jsonl.go/go.mod/go.sum）
- test_snapshot: 2a4af3d59ad5868edee5afe4dd43ccd6c4e155392fa576180d742b59e9c08a55（jsonl_test.go）
- 结论：无违规、无越界修改；改动均在 editable_scope 内。

## 本轮变更（相对上一轮子进程测试验证）
- jp.go runMain 在 --jsonl 分支新增用法校验：
  - `c.Bool("ast")` → `--ast cannot be used with --jsonl`，退出 1。
  - `c.Bool("unquoted")` 为 true → `--unquoted cannot be used with --jsonl`，退出 1；`--unquoted=false`（布尔 false）不报错。
  - `c.String("expr-file") != ""` 且 `len(c.Args()) > 0` → `Cannot provide both an expression argument and -e/--expr-file`，退出 1。
  - 表达式语法错误保持 runJSONL 编译前 errMsg 退出 1（位置参数与 -e/--expr-file 两条路径一致）。
  - 旧模式（非 --jsonl 单文档）的 --ast/--unquoted/-e 语义不变；--jsonl 模式表达式入口分发逻辑不变。
- README.md 新增「JSON Lines Mode (--jsonl)」章节：输入方式（stdin 或 -f/--filename，表达式经位置参数或 -e/--expr-file 二者之一，双入口为用法错误）、流式输出、空白行跳过但计入物理行号、--max-record-bytes 字节长度限制（默认 1048576、1..67108864）、--on-error stop/skip 策略、退出码 0/1/2/3；并说明 --ast/--unquoted 在 --jsonl 下不可用、--unquoted=false 不算开启。
- jsonl_test.go 新增 8 个 runMain 层回归测试：
  - `TestJSONLPositionalExpressionEntry`：`--jsonl -f <in> foo` 退出 0，输出 `"bar"\n"baz"\n`。
  - `TestJSONLExprFileEntry`：`--jsonl -f <in> -e <expr>` 退出 0，输出 `"bar"\n`。
  - `TestJSONLBothExpressionEntriesExitsOne`：位置表达式 + `-e` 同时给退出 1，stderr 含 expr-file 用法信息。
  - `TestJSONLPositionalSyntaxErrorExitsOne`：位置表达式语法错误退出 1，stderr 含 SyntaxError。
  - `TestJSONLExprFileSyntaxErrorExitsOne`：`-e` 表达式语法错误退出 1，stderr 含 SyntaxError。
  - `TestJSONLASTWithJSONLExitsOne`：`--jsonl --ast foo` 退出 1，无 AST 输出。
  - `TestJSONLUnquotedWithJSONLExitsOne`：`--jsonl --unquoted foo` 退出 1。
  - `TestJSONLUnquotedFalseAllowed`：`--jsonl --unquoted=false -f <in> foo` 退出 0，输出引号 JSON。
- 未删除任何既有测试或失败断言；旧模式行为未改。

## 端到端 CLI 实测（本地 review 佐证）
用临时目录构建真实 `jp` 二进制后的实测：
- `jp --jsonl -f in.jsonl foo` → 退出 0，输出 `"bar"` `"baz"`（位置表达式入口可用）。
- `jp --jsonl -f in.jsonl -e expr.txt` → 退出 0（-e 入口可用）。
- `jp --jsonl -f in.jsonl -e expr.txt foo` → 退出 1，stderr `Cannot provide both an expression argument and -e/--expr-file`。
- `jp --jsonl -f in.jsonl badexpr@` → 退出 1，stderr SyntaxError。
- `jp --jsonl -f in.jsonl -e bad.txt` → 退出 1，stderr SyntaxError。
- `jp --jsonl --ast foo` → 退出 1，stderr `--ast cannot be used with --jsonl`。
- `jp --jsonl --unquoted foo` → 退出 1，stderr `--unquoted cannot be used with --jsonl`。
- `jp --jsonl --unquoted=false -f in.jsonl foo` → 退出 0，输出 `"bar"` `"baz"`（--unquoted=false 不算开启）。
- `jp --unquoted -f in.jsonl foo` → 退出 0，输出 `bar`（旧模式 --unquoted 不回归）。
- `jp --unquoted=false -f in.jsonl foo` → 退出 0，输出 `"bar"`（旧模式 --unquoted=false 不回归）。
- `jp --ast foo` → 退出 0，输出 AST（旧模式 --ast 不回归）。
- `test/vendor/bats/libexec/bats test/cases` → 1..11 ok（test 8 为既有 skip）。
- `test/jp-compliance -d test/compliance/ -e ./jp` → OK。
- `go test -count=1 ./...` → 48 个测试全部通过。
- `go test -count=1 -coverprofile=coverage.out ./...` → coverage 76.1% of statements（不设额外阈值）。
