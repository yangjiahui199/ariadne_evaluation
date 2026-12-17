# implement 日志 0002：补齐逐字节比较边界验收 AC-7..AC-11

- 时间：2026-12-05T10:09:51Z
- 节点：dev_flow_ablation/implement
- 结论：succeeded（updated，待 CI 验证）

## 上游确认
- 需求计划 `artifacts/dev-flow/requirement-plans/result.json` 结论 succeeded，`gate.passed=true`。
- 计划已更新（10:00:01Z）：新增 AC-7..AC-11（完整 16 字节、首个不同字节决定结果、末字节参与、无符号字节、非版本位/时间排序），并使 implement 与 ci_test 失效。
- 既有实现（09:25:27Z）已提供 Compare 与基础测试，本轮按新验收补齐边界用例与记录。

## 代码变更（本轮增量）
- util.go：Compare 公开 GoDoc 注释补充“不依赖 timestamp-based ordering”，明确非时间排序语义；实现本身不变（bytes.Compare(a[:], b[:]) 已覆盖完整 16 字节逐字节无符号字典序）。
- util_test.go：新增 3 个边界用例：
  - “first differing byte decides regardless of later bytes”（首个不同字节决定结果，后续字节 0xff vs 0x00 不影响）。
  - “raw byte order not version-based ordering”（byte6 高 4 位版本 4 vs 1，但 byte0 0x01 vs 0x02 决定结果，证明非版本排序）。
  - “bytes after timestamp region decide result”（v1 时间戳区域字节 0-7 相同，第 9 字节 0x80 vs 0x00 差异被反映，证明非时间排序）。
- README.md 本轮未改（既有 Compare 章节已满足）。

## 范围校验
- 仅 util.go、util_test.go（相关 _test.go）、README.md 变更；uuid.go、version*.go、hash.go、dce.go、node*.go、time.go、marshal.go、null.go、sql.go、doc.go、go.mod 未改。

## 快照（10:09:51Z 重算）
- 基线 review：84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8（改动前，不覆盖）。
- source：a0eae0120d18bd36f54a2696baa5770131e3b1e3310680f524f70274d103a2b5（17 项）。
- test：4e322091e944511bba1c8b6d58eb0a98b8d5dbad5c996c5c4f628a3a29dd63dd（6 项）。
- review：db54e7e4ac380af8fbab05fd1fc00649e55e7ac56b167a44c8412cb7ea0802f9（32 项）。

## 失效记录
- 源码与测试变更使旧 ci_test 证据失效，invalidated_nodes=["dev_flow_ablation/ci_test"]。

## 本轮范围
- 只完成代码与测试实现并更新实现记录，未执行本地 review、go test 或编译/部署/功能测试/AB/CD（留待后续 ci_test 阶段）。
