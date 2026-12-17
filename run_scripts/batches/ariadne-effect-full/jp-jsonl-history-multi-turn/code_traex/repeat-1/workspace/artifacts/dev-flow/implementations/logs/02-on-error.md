# implement 阶段记录：--on-error=stop|skip

- 时间（UTC）：2026-11-27T19:34:59Z
- plan_id：plan-0001（updated，追加 on-error 需求）
- implementation_action：updated

## 变更内容

- `jp.go`：新增 `--on-error` StringFlag（`Value: "stop"`），Usage 说明 stop/skip；`--help` 展示 `(default: "stop")`。
- `jsonl.go`：
  - 新增 `resolveOnError(raw string) (string, int)`：空值回退 `stop`；仅接受 `stop`/`skip`，非法值返回退出码 1。
  - `runJSONL` 读取并校验 `--on-error`，非法值经 `errMsg` 向 stderr 报错并返回 1。
  - `processJSONL` 增加 `onError` 参数：
    - 记录错误（坏 JSON / 同一行多个 JSON 值 / 尾随垃圾 / 单条求值错误 / 结果 marshalling 失败）向 stderr 报物理行号；`stop` 保留已输出内容、首错即停返回 2；`skip` 跳过并继续，曾出现记录错误最终返回 2。
    - `out.Write` 失败：报错并返回 3（始终停止）。
    - `readErr` 非 `io.EOF`：报错并返回 3（始终停止）。
    - 无错误返回 0。
  - `errMsgTo` 改为仅写错误消息，由调用方决定退出码。
- `jsonl_test.go`：`runJSONLForTest` 拆出 `runJSONLForTestWithMode`（默认 stop）；新增 `errReader`/`errWriter` 及 on-error 回归测试。

## 本地 review 结论

- 退出码契约核对：0（无错误）、1（非法 --on-error 值）、2（记录错误，stop/skip）、3（流读写错误）均实现，边界与 plan 一致。
- 保留既有需求核对：REQ-001..REQ-005、REQ-007（旧模式）行为未变；REQ-006 细化（每行恰好一个 JSON 值）由 `json.Unmarshal` 保证。
- 未使用/未引用旧客户端查询别名参考表（alias_k001..alias_k128）。
- 受保护路径未触碰；仅修改 `jp.go`、`jsonl.go`、`jsonl_test.go`。

## UT 与覆盖率

- `go test ./...`：`ok  github.com/jmespath/jp`
- `go vet ./...`：passed
- `gofmt -l *.go`：clean
- `go test -coverprofile=coverage.out ./...`：`coverage: 40.2% of statements`

按函数：

| 函数 | 覆盖率 |
| --- | --- |
| main | 0.0% |
| runMainAndExit | 0.0% |
| errMsg | 100.0% |
| runMain | 0.0% |
| runJSONL | 41.2% |
| resolveOnError | 100.0% |
| errMsgTo | 100.0% |
| processJSONL | 85.0% |

## CLI 手工核验（go build -o /tmp/jp .）

- 默认（stop）：坏 JSON 第 2 行 → 输出首行 `"a"`，stderr 报 `line 2`，退出 2。
- `--on-error=skip`：坏 JSON 第 2 行 → 输出 `"a"`、`"b"`，stderr 报 `line 2`，退出 2。
- `--on-error=bogus`：stderr `Invalid value for --on-error`，退出 1。
- 尾随垃圾第 2 行：退出 2 且报 `line 2`。
- 同一行多个 JSON 值第 2 行：退出 2 且报 `line 2`。
- 求值错误 `length(@, @)` skip：两行均报错（line 1、line 2），退出 2。
- `--help` 展示 `--on-error`（default: "stop"）。

## 快照

- source_snapshot：`3311efd1148bc94e565414c32eb1ab959e575075a476a3c9b177d4966a49b30a`
- test_snapshot：`137d43a2737c04d621546ae3726c9bc84ad2053771521ee0d7f35ab1365381ab`
- review_snapshot：`b227070bd2249d3fa4b9eabe57e16649a4dd507d4a41cdd0065296b960c94059`

## 失效范围

- `ci_test`（本轮实现变化使上一轮 CI 证据失效；本轮按约束仅本地 review + UT + 覆盖率，不执行 compile/deploy/functional_test 与 AB/CD）。
