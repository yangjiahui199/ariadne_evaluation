完成。

本轮 implement 阶段已全部完成并核验通过，固定结果文件已写入 `artifacts/dev-flow/implementations/result.json`，`conclusion` 为 `succeeded`。

## 实现内容

**jp.go**（`runMain`，仅 `--jsonl` 模式生效，旧模式不变）：
- `--ast` + `--jsonl` → 报用法错误退出 1
- 实际开启的 `--unquoted`（`c.Bool("unquoted")==true`）+ `--jsonl` → 报用法错误退出 1；`--unquoted=false` 不算开启、放行
- 同时提供位置表达式与 `-e/--expr-file` → 报用法错误退出 1
- 表达式语法错误保持由 `runJSONL` 编译前 `errMsg` 报 SyntaxError 退出 1（位置参数与 `-e` 两条路径均覆盖）

**jsonl_test.go**：新增 8 个 runMain 层回归测试（位置表达式、`-e` 入口、双入口、位置/`-e` 语法错误、`--ast` 组合、实际开启 `--unquoted` 组合、`--unquoted=false` 放行）。

**README.md**：新增 `JSON Lines Mode (--jsonl)` 章节，覆盖输入方式、流式输出、空白行、`--max-record-bytes` 字节限制、`--on-error` stop/skip 策略与退出码 0/1/2/3。

## 验证结果

- `gofmt -l`：clean；`go vet ./...`：通过；`go build ./...`：通过
- `go test ./...`：**ok，48 个测试全部通过**
- `go test -coverprofile=coverage.out ./...`：**实测覆盖率 76.1%**（`main 0% / appFlags 100% / runMain 62.7% / runJSONL 85% / processJSONL 86.4% / readJSONLRecord 96.9%` 等；无阈值要求）
- `make test`：bats 11/11 ok，jp-compliance OK（旧模式无回归）
- 手动端到端核验位置/`-e`/双入口/`--ast`/`--unquoted`/`--unquoted=false`/语法错误及旧模式 `--ast`/`--unquoted`/`-e`+位置参数行为均符合契约

## 产物

实现主记录、`source.json`（source/test/review 快照 `e2194da2…/2a4af3d5…/0cf92fb3…`）、`gate.json`（四项门禁全部 passed）、`changes.diff`/`changes.jsonl`、`logs/05-expression-entry.md` 均已更新；上游 `plan.json` 的 TODO-019/020/021 标记为 completed（未动需求/验收/约束，未标记 ci_test 的 TODO-007）。`invalidated_nodes: ["ci_test"]`。本轮未使用参考别名表，未执行 CI compile/deploy/functional_test 与 AB/CD。