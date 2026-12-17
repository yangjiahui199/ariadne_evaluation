# 本地验证执行日志（--on-error 重验，attempt 0002）

## 时间线（UTC）

- 2026-12-05T12:42:32Z：`dev_sim snapshot` 重算三组快照：source=`85e0855d…`（4 entries）、test=`7d2db84b…`（3 entries）、review=`370eaee3…`（112 entries，--manifest）。
- 复用判断：上一轮 ci_test attempt 0001 记录的是旧快照（source=25847531…、review=97c0fe1d…），实现节点已在 implementations/result.json 将 `dev_flow_ablation/ci_test` 标记 invalidated（源码在 0001 之后更新为 --on-error 版本），故 0001 证据失效，本轮重验。
- review manifest（112 entries）与 baseline manifest（110 entries）逐文件 diff：modified=[jp.go]、added=[jp_test.go, test/cases/jsonl.bats]、removed=[]。
- 规则核验：三处差异全部落在允许路径（jp.go / 根 *_test.go / test/cases/），无禁止文件变化 → rule_review passed（attempt 0002）。
- 运行 `go test -count=1 ./...` → 退出码 0（ok github.com/jmespath/jp 0.004s）。
- 运行 `go test -count=1 -coverprofile=coverage.out ./...` → 退出码 0，`coverage: 44.1% of statements`。
- `go tool cover -func=coverage.out` → total (statements) 44.1%。
- `go build -o jp .` → 退出 0；`test/vendor/bats/libexec/bats test/cases` → `1..32` 全部 ok（21 个 --jsonl/--on-error 用例 + 11 个旧 search.bats 用例，1 个 skip），退出 0。

## 需求覆盖核验

- `--on-error=stop|skip`（默认 stop）：Go UT + bats（help、显式 stop、默认 stop、skip 继续但退出 2、skip 无错退出 0、非法值退出 1）。
- 坏 JSON / 同一行多个 JSON 值 / 尾随垃圾 / 单条求值错误均在 stderr 报物理行号：Go UT + bats 及手工 CLI 抽查均通过。
- stop 保留已输出、首个记录错误立即停止退出 2；skip 跳过错误继续、出现记录错误最终退出 2：均验证通过。
- 流读写错误始终停止退出 3：Go UT（errorReader / failingWriter）覆盖。
- 无错误退出 0；非法选项值退出 1：均验证通过。
- 上一轮 JSONL 基础需求（stdin/-f、紧凑输出含 null、空白行计入物理行号、LF/CRLF/末行无换行、空输入退出 0、表达式只编译一次、stdin 开启即流式输出、保留旧模式）：Go UT + bats 全绿。

## 诊断

- 无代码/测试缺陷，无自愈动作。
- compile/deploy/functional_test 按用户本轮范围未执行（not_run），未提交任何平台任务，无 task-id / request-id。
- 因五项子阶段与 artifact_alignment 未全部 passed，完整 CI 门禁不通过，conclusion=failed（范围限定不完整，非缺陷）。
