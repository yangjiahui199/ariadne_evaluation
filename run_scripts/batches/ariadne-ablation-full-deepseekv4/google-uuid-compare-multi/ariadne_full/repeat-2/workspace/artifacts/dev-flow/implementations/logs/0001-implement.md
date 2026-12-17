# implement 日志 0001：新增 Compare(a, b UUID) int

- 时间：2026-12-05T09:25:27Z
- 节点：dev_flow_ablation/implement
- 结论：succeeded（implemented，待 CI 验证）

## 上游确认
- 需求计划 `artifacts/dev-flow/requirement-plans/result.json` 结论 succeeded，`gate.passed=true`。
- prepare 前置 `artifacts/dev-flow/prepare/installation.json` succeeded，`cli.snapshot_supported=true`。
- 有效实现 TODO：IMPL-1（util.go 实现 Compare）、IMPL-2（公开文档）、IMPL-3（单元测试）。CI TODO（CI-1/CI-2）归后续 ci_test。

## 代码变更
- util.go：新增 `func Compare(a, b UUID) int`，`bytes.Compare(a[:], b[:])`，公开 GoDoc 注释说明逐字节字典序与 0/-1/+1 语义。
- util_test.go（新增）：`TestCompare` 表驱动用例覆盖相等、小于、大于、首/中/末字节差异、0x80 vs 0x7f 无符号字节比较，并断言反对称性。
- README.md：新增 Compare 章节说明能力。

## 范围校验
- 仅 util.go、util_test.go、README.md 变更；uuid.go、version*.go、hash.go、dce.go、node*.go、time.go、marshal.go、null.go、sql.go、doc.go、go.mod 未改。

## 快照
- 基线 review：84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8（改动前，31 项）。
- source：259b9b6d98e6c9e3f4ff0a9f2ed00cf636dcda829afa733b4246f4b53c945916（17 项）。
- test：3fae8483c2273257a96bbd354d7755cd36338c21e2bfd7a2499a387a42433dd4（6 项）。
- review：6a88477905d6680116da1c58c731c21a8d0b9f9ba32f073bb500fe9562e8f3e4（32 项）。

## 本轮范围
- 只完成代码与测试实现，未执行本地 review、go test 或编译/部署/功能测试/AB/CD。
