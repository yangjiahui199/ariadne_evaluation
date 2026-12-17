完成。

本轮（turn 7）为验证/对账，已按 `dev_flow/implement` 阶段要求执行完毕，结果如下：

**需求核验**：累计有效需求 R-001..R-039 全部对应真实代码，无缺失、无偏离、未追加功能。

**业务改动范围**：仅 `jp.go`（+231/-4）、`README.md`（+60）、`jp_test.go`（新增 63 个测试）；`go.mod`/`go.sum`/`scripts/`/`test/`/`.github/` 等受保护路径均未改动。

**本地 UT 与覆盖率（本轮真实输出与退出码）**：
- `go test -count=1 ./...` → 退出码 0，63 个测试全部通过
- `go test -count=1 -coverprofile=coverage.out ./...` → 退出码 0，**实测语句覆盖率 37.5%**（processJSONL 95.2%、readRecordLine 82.1%；main/runMain/runJSONL 等由 CLI 子进程 exec 覆盖）
- `gofmt -l` / `go vet ./...` → 退出码 0，干净

**快照**：source/test/review 三组 `dev_sim snapshot` 复算结果与 turn 6 完成记录完全一致（source=003b1760…、test=14909d10…、review=aef98053…），确认无代码变化，未发现回归。

**产物**：`implementation_action=reused`、`invalidated_nodes=[]`；真实输出与退出码已保存至 `logs/turn7-*`，日志 `0007-implement.md`、`implementation.json`、`gate.json`、`source.json`、`changes.jsonl` 均已更新。

**门禁结果**：已写入固定文件 `artifacts/dev-flow/implementations/result.json`：
```json
{"conclusion": "succeeded"}
```