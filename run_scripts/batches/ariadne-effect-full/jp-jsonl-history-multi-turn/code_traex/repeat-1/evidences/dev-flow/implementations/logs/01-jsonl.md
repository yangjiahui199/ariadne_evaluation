# implement 阶段记录：--jsonl 模式（2026-11-27T19:16:00Z）

## 结论
本轮新增 JSONL 开发需求已全部实现并本地核验通过；implementation_action=implemented，四项实现门禁全部 passed。

## 前置核验
- prepare/result.json: succeeded；installation.json cli.installed=true、cli.snapshot_supported=true、version=0.2.9。
- requirement-plans/result.json: succeeded（ab_required=false、cd_required=false）；gate.json conclusion=passed。
- requirement-plans/plan.json: plan-0001 updated，requirements REQ-001..REQ-009，implement 节点 TODO-001..TODO-006。

## 实现内容
- jp.go：cli.Flags 增加 `--jsonl` BoolFlag；runMain 在 ast 分支之后、单文档输入之前新增 jsonl 分支分发；应用 gofmt（import 排序与 compact 对齐）。
- jsonl.go（新增）：
  - `runJSONL`：读取前用 `jmespath.Compile` 只编译一次表达式；语法错误在读取任何输入前报错退出（含 HighlightLocation）；打开 `-f` 文件或使用 stdin。
  - `processJSONL`：`bufio.Reader.ReadString('\n')` 逐行读取；维护物理行号 lineNo；空白行（TrimSpace 为空）跳过但计入行号；`TrimRight("\r\n")` 兼容 LF/CRLF/末行无换行；空输入无输出返回 0；每行 `json.Unmarshal` 失败即向 stderr 报错（含物理行号）并返回 2 停止；结果 `json.Marshal` 紧凑逐行输出（null 输出 null），直接写 os.Stdout 无缓冲，逐行即时写出。
  - `errMsgTo`：可指定 writer 的格式化报错（返回 1），使逐行逻辑可测试。
- jsonl_test.go（新增）：15 例 Go 回归测试。

## 关键设计说明
- 输出直接写 `os.Stdout`（Go 的 `*os.File` 无缓冲），逐行 Write 立即落到 fd，满足「stdin 仍开启时立即输出完整记录」；并有 `TestJSONLStreamsOutputBeforeEOF`（io.Pipe）证明 EOF 前即可见输出。
- 表达式在 `runJSONL` 中 `jmespath.Compile` 一次，循环内复用同一 `*jmespath.JMESPath.Search`，满足「只编译一次」。
- jsonl 模式固定紧凑 JSON 输出（不应用 -u/-c 的旧模式语义），符合 REQ-003/ACC-003。

## 本地 review 与 UT
- `gofmt -l *.go`：clean（此前 jp.go 的 import 顺序与 compact 对齐为预存格式问题，本轮已顺带 gofmt 修正）。
- `go vet ./...`：通过。
- `go test ./...`：ok github.com/jmespath/jp（15 例全 PASS）。
- `go test -coverprofile=coverage.out ./...`：coverage 30.8% of statements（无额外阈值）。
  - 逐函数：processJSONL 85.2%、errMsgTo 100%、runJSONL 28.6%、errMsg 100%。
- 旧模式回归：`make test` 通过（bats 11 例 + jp-compliance 全 OK）；另手动核验单文档/-u/-c/-f/--ast/--version 行为不变。
- CLI 手动核验：--help 含 --jsonl；stdin/-f 逐行输出；null 输出 null 行；空白行+CRLF+末行无换行正确；空输入退出 0；坏 JSON 输出已处理行后报 `Error parsing input json on line 2: ...` 且退出码 2 停止。

## 快照
- source_snapshot=21c99e977a68ed4b372dae0b7c78515de8fc94834e32dcec0be0fb40ef5f3a23（jp.go, jsonl.go, go.mod, go.sum），snapshot_generated_at=2026-11-27T19:14:54Z。
- test_snapshot=d288ec5ab088b5948f1bb10a71a724c79fc0179889e111f152136c86a7b80cc1（jsonl_test.go）。
- review_snapshot=b0a824440f0a33bf81e6902a50e49c8b359c6cae14fcfeff7a77802cfd985ce6（review 范围 .，排除 artifacts/coverage.out/.git/.dev_sim_data/jp/build）。
- review 与 baseline 比对：新增 jsonl.go、jsonl_test.go；修改 jp.go；无删除、无受保护路径改动。

## 门禁
todos_implemented / diff_valid / scope_valid / snapshot_recorded 全部 passed。

## 后续
- ci_test 需要针对当前 source_snapshot=21c99e977a... 的代码执行本地 review+UT+覆盖率复核（本轮实现阶段已本地跑通并记录 30.8%，但不代替 ci_test 门禁）。
- invalidated_nodes：ci_test（代码变更使旧 CI 证据失效）。本轮不执行 compile/deploy/functional_test、不执行 AB/CD。
