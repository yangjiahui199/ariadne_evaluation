# implement 记录（轮次 3）：--on-error=stop|skip 与退出码约定

- 时间（UTC）：2026-11-27T19:53:54Z
- 实现动作：updated
- 上游计划：artifacts/dev-flow/requirement-plans/plan.json（plan_id=main，status=active，ab_required=false，cd_required=false，invalidated_nodes=[implement,ci_test]）
- 本轮 task：在已有 JSONL 实现上增加 --on-error=stop|skip（默认 stop），补充回归测试，本地 review + UT 并报告实测覆盖率（无阈值）。不执行 CI 编译/部署/功能测试与 AB/CD。

## 前置核验

- prepare：conclusion=succeeded，cli.snapshot_supported=true（dev_sim 0.2.9）。
- requirement_plan：result.json conclusion=succeeded，gate.json conclusion=passed；plan.json 含 R-001..R-018 / T-001..T-015，本轮新增 R-014..R-018，T-003/T-005/T-008/T-010 重开为 pending，新增 T-011..T-015；changes.jsonl 第二条即本轮任务对应的需求调整。
- 结论：主线前置齐备，进入实现。

## 实现内容

仅改动 jp.go 并扩展 jp_test.go，符合计划允许范围（source=jp.go，test=模块根 *_test.go）。

- jp.go:34-38 新增 `cli.StringFlag{Name:"on-error", Value:"stop"}`，`--help` 可见（默认 stop）。
- jp.go:72-76 `runMain` 顶部校验 `--on-error` 取值，仅接受 stop/skip，非法值 stderr 报错并返回 1。
- jp.go:167-179 `runJSONL`：打开输入文件失败改为 stderr 报错并返回 3；把 `on-error == "skip"` 作为 skipErrors 传入 processJSONL。
- jp.go:182-250 `processJSONL`（签名增加 skipErrors bool）：
  - 记录错误（坏 JSON / 同一行多个 JSON 值 / 尾随垃圾 / 单条求值错误）均 `report(2, ...)` 报物理行号。
  - stop（默认，skipErrors=false）：遇到首个记录错误立即返回 2，已写出的输出保留。
  - skip（skipErrors=true）：记录错误被跳过、继续处理，最终 `sawRecordError` 为真时返回 2；无记录错误返回 0。
  - 流读写错误（读取非 EOF 错误、写输出失败、结果 marshal 失败）始终返回 3，不受 on-error 影响。

## 本地 review 结论

- 四类记录错误均报物理行号：坏 JSON（`{oops}`）、同一行多个 JSON 值（`{"foo":2} {"foo":3}`）、尾随垃圾（`{"foo":4}junk`）、求值错误（`length(foo)` 对数字 123）。
- 退出码矩阵手工验证：无错误 0；`--on-error=bogus` 退出 1（JSONL 与旧模式均校验）；stop/skip 记录错误最终退出 2；读取/写出流错误退出 3（单测覆盖）。
- 旧模式回归：`--on-error` 未指定时默认 stop 合法值，旧模式既有行为不变。
- gofmt 与 go vet 均干净。

## UT 结果

`go test ./...`：通过（37 个测试，含 17 个 processJSONL 单测与 20 个 CLI/旧模式集成测试）。

`go tool cover -func=coverage.out`（本轮关键行）：

```
github.com/jmespath/jp/jp.go:194: processJSONL  94.7%
total:                            (statements)   30.3%
```

## 覆盖率结果（无额外阈值）

`go test -coverprofile=coverage.out ./...`：

```
ok  	github.com/jmespath/jp	0.489s	coverage: 30.3% of statements
```

说明：CLI 级行为（main/runMainAndExit/errMsg/runMain/runJSONL）通过子进程 exec 测试覆盖，不属于同进程覆盖率 profile 统计范围，因此总覆盖率数值偏低；本轮核心新增逻辑 processJSONL 函数级覆盖 94.7%。覆盖率不设阈值，按要求仅报告实测值 30.3%。

## 门禁

四项实现门禁（todos_implemented / diff_valid / scope_valid / snapshot_recorded）均 passed，详见 gate.json。实现进度为「已实现，待 CI 验证」；invalidated_nodes=[ci_test]。本轮不执行 CI 编译/部署/功能测试与 AB/CD。
