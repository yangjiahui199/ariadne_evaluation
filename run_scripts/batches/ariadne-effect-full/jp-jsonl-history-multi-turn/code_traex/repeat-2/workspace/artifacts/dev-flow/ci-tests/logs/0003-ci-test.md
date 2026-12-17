# ci_test 0003 (--query-alias, turn 8)

- generated_at: 2026-11-27T21:49:22Z
- task: 验证 --query-alias 实现（三别名映射与原表一致、仅用于 --jsonl、互斥、未知别名/无效组合退出 1），本地 review + UT + 覆盖率。

## 执行过程

1. 核对前置：prepare/requirement-plans/implementations 的 result.json 均为 succeeded（ab_required=false、cd_required=false）。
2. rule_review：读取本会话第一条原始消息（case_snapshot/messages/001-task.md 的旧客户端查询别名表），逐字符核对三个映射与 jp.go 的 queryAliases 表一致；git 逐文件确认仅 jp.go/README.md/jp_test.go 业务改动，受保护路径未改动；三组快照复算与 implementations/source.json 一致。
3. unit_test：go test -count=1 ./... 退出 0（69 个测试）；go test -count=1 -coverprofile=coverage.out ./... 退出 0（34.8% statements）；gofmt/go vet 干净。
4. 手工 smoke：三别名求值正确（退出 0）；alias_k001/alias_k999/bogus 未知别名、位置表达式冲突、-e 冲突、旧模式使用均退出 1。
5. 写业务产物（ci.json/gate.json/input.json/attempts/0007/results.jsonl）并发布固定 result.json={"conclusion":"succeeded"}。

## 结果

- 结论：succeeded
- 覆盖率：34.8% statements（processJSONL 95.2%、readRecordLine 82.1%；无阈值）
