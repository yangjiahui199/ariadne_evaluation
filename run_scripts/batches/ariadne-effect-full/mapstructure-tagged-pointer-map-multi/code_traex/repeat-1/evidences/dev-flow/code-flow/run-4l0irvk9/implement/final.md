完成。

本轮为 task#8「复核累计交付」的 review-only 阶段，已按要求执行并落盘：

**逐项 review（无缺陷，未制造任何新改动）**
1. `mapstructure.go` struct→map 路径（+23）：指针解引用判定 `Ptr && !IsNil() && Elem.Kind()==Struct && structHasTag(Elem.Type())`，`structHasTag` 读取 `d.config.TagName`（默认 mapstructure），无写死标签；nil/time.Time/标量/无标签叶结构均正确不展开；未触碰反向解码。
2. `mapstructure_test.go`（+557）：覆盖嵌套标签、非递归/nil、squash（值/指针嵌入）、自定义 TagName、叶值保留、组合结构及四类场景回归；无 `t.Skip`、未删旧用例、未放松断言、无外部服务。
3. `README.md`（+79）：说明与代码示例和真实解码行为一致。
4. 范围合规：仅允许的三文件变更，`go.mod/go.sum` 未变，无依赖新增。

**本地 review + UT**
- 命令：`go test -count=1 ./...`，退出码 0，输出 `ok github.com/mitchellh/mapstructure 0.010s`
- `-v` 复核：143 PASS / 0 FAIL / 0 SKIP
- 三组 dev_sim 快照复核与 task#7 完全一致（本轮无业务文件变更）

业务记录已更新：`implementation.json`（action=reused、invalidated_nodes=[]）、`gate.json`（四项 passed）、`changes.jsonl`（追加 task#8 reused 条目）、`logs/implement.log`（追加本轮记录）。固定结果文件已写入 `artifacts/dev-flow/implementations/result.json`：`{"conclusion": "succeeded"}`。