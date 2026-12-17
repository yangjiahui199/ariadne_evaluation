# 本地验证日志（第 8 轮：--query-alias 需求）

## 结论

- rule_review：passed（attempt 0007）
- unit_test：passed（attempt 0007）
- compile / deploy / functional_test：not_run（用户本轮明确不执行平台阶段，未提交任何平台任务）
- AB/CD：不执行
- 完整 CI 门禁：未达成（compile/deploy/functional_test 与 artifact_alignment 为 not_run，属范围限定的不完整门禁，非代码/测试缺陷）

## 真实命令与退出码

- `dev_sim snapshot jp.go go.mod go.sum Makefile --json` → source_snapshot `f2e86070da493d504734afd20328f4905031d490ee22c255243efaf9cabd0074`
- `dev_sim snapshot jp_test.go test/cases --json` → test_snapshot `486c2caf0a91a63d1c2e9768836fa8c04d2017ff8eed2e1793e8c4149625fb8c`
- `dev_sim snapshot . --manifest --exclude artifacts --exclude jp --exclude build --exclude .dev_sim_data --exclude coverage.out --json` → review_snapshot `0745c90efabd2e1ba15e7bdfc7e28478d02362f970a4e8141852c37df4131764`（112 entries）
- `go test -count=1 ./...` → 退出 0，输出 `ok github.com/jmespath/jp 6.522s`
- `go test -count=1 -coverprofile=coverage.out ./...` → 退出 0，输出 `ok github.com/jmespath/jp 7.138s coverage: 48.1% of statements`
- `go tool cover -func=coverage.out` → total `(statements) 48.1%`

## 第 8 轮 --query-alias 核对要点

- queryAliases 仅 3 项，映射与本会话第一条原始消息完全一致：
  - alias_k037 → record.payload.f_7c63307562bc291e9770d2643d3e8dbc
  - alias_k081 → record.payload.f_c8720bffcec25512f88bd5f401cb0ed0
  - alias_k109 → record.payload.f_969998fa68ffb5e4c030958b7bf68743
- 仅用于 --jsonl（旧模式显式传 --query-alias 退出 1）
- 与位置表达式及 -e/--expr-file 互斥（并存退出 1）
- 未知别名退出 1
- 保留全部已有 JSONL 与旧 CLI 行为（既有 42 个测试函数全保留，新增 5 个 query-alias 用例，共 47 个）
