# implement 日志 0005：更新 Compare 公开文档说明（REQ-3/AC-18）

- 时间：2026-12-05T12:04:40Z
- 节点：dev_flow_ablation/implement
- 结论：succeeded（updated，待 CI 验证）

## 上游确认
- 需求计划 `artifacts/dev-flow/requirement-plans/result.json` 结论 succeeded，`gate.passed=true`。
- 计划已更新（11:47:34Z）：REQ-3 细化为「更新 Compare 的公开文档说明（util.go GoDoc 或 README.md）」，新增 AC-18（文档明确说明无符号字典序、16 字节、-1/0/+1、非时间顺序并含兼容例子）与 CON-11（文档改动仅限 util.go 公开 GoDoc 或 README.md 说明内容），IMPL-2 的 acceptance_ids 更新为 AC-1/AC-5/AC-18，并使 implement 与 ci_test 失效。
- 既有实现（11:23:58Z）已提供 Compare 实现、完整回归测试与早期文档；本轮按更新后的计划补齐公开文档说明并落盘快照。

## 代码变更（本轮增量，仅文档说明）
- util.go：更新 `Compare(a, b UUID) int` 的公开 GoDoc，明确对整个 16 字节 UUID 按无符号字典序比较、返回 -1（a<b）/0（a==b）/+1（a>b）、不是时间顺序（非版本位/时间排序）；补充首个不同字节决定结果、末字节（第 16 字节）参与、字节按无符号比较（0x80 > 0x7f）的边界；新增可直接用作 sort.Slice 排序比较器（反对称、可传递、不修改参数、不改变 String 表示）的兼容例子（含 MustParse 示例）。函数体未改，仍为 `bytes.Compare(a[:], b[:])`。
- README.md：补充 `Compare` 章节，说明逐字节字典序与 0/-1/+1 返回值。
- util_test.go：本轮未改（既有用例已覆盖 AC-4/AC-7..AC-17）。

## 未修改
- 未修改 Compare 函数体、UUID 表示/生成/解析逻辑、依赖（go.mod 不变）与不相关行为。

## 范围校验
- 本轮仅 util.go 的公开 GoDoc 注释与 README.md 说明内容变更，符合 CON-11 与允许目录；uuid.go、version1/4/6/7.go、hash.go、dce.go、node*.go、time.go、marshal.go、null.go、sql.go、doc.go、go.mod 未改。

## 快照（12:04:40Z 重算）
- 基线 review：84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8（改动前，不覆盖）。
- source：67ec55c26ab352da04cc3d6e3907ffc1da1d0267211d9352269fb78c1bce637d（17 项，util.go GoDoc 变更）。
- test：d405015d791be5efebd8cd9d27aee3cc7823fa3a7890adbe60b7e63394f881b5（6 项，本轮未变）。
- review：00a80908c8c140743154c3b576bdcac431b751ec8401676f93e60926a04606ed（32 项，util.go + README.md 变更）。

## 产物落盘
- 更新 source.json（source/review 快照 ID、时间与 raw_responses）、implementation.json（source/review 快照、IMPL-2 的 AC-18 映射与 evidence）、result.json（source_snapshot、snapshot_generated_at、evidence_refs 增加本日志）。
- 追加 changes.jsonl 一条 updated 记录（REQ-3/IMPL-2，files=util.go、README.md）。
- 刷新 input.json 与 gate.json；changes.diff 重写为当前真实 diff（含更新的 util.go GoDoc 与 README.md）。

## 失效记录
- 文档说明变更使旧 ci_test 证据失效，invalidated_nodes=["dev_flow_ablation/ci_test"]。

## 本轮范围
- 完成公开文档说明更新并按 implement 输出契约落盘快照与产物；正式规则 review、UT（go test -count=1 ./...）、覆盖率、编译、部署、功能测试留待后续 ci_test 阶段执行。
