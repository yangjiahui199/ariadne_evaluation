# implement 日志 0003：补齐排序比较器性质验收 AC-12..AC-16

- 时间：2026-12-05T10:43:50Z
- 节点：dev_flow_ablation/implement
- 结论：succeeded（updated，待 CI 验证）

## 上游确认
- 需求计划 `artifacts/dev-flow/requirement-plans/result.json` 结论 succeeded，`gate.passed=true`。
- 计划已更新（10:35:10Z）：新增 REQ-5/REQ-6 与 AC-12..AC-16（可用作普通 UUID 排序比较器、反对称、可传递、不修改任何 UUID 值、不改变原 String 表示），并使 implement 与 ci_test 失效。
- 既有实现（10:09:51Z）已提供 Compare 与逐字节边界用例（AC-7..AC-11），本轮按新验收补齐排序比较器性质用例与记录。

## 代码变更（本轮增量）
- util.go：Compare 公开 GoDoc 注释补充“可用作排序比较器、反对称、可传递、不修改参数、不改变 String 表示”；实现本身不变（bytes.Compare(a[:], b[:]) 已覆盖完整 16 字节逐字节无符号字典序并满足排序比较器性质）。
- util_test.go：新增 5 个用例：
  - `TestCompareAntisymmetry`：对固定 UUID 集合全序断言 Compare(a,b)==-Compare(b,a)（AC-13）。
  - `TestCompareTransitivity`：全序断言 a<=b 且 b<=c 蕴含 a<=c（AC-14）。
  - `TestCompareAsSortComparator`：用 sort.Slice + Compare 排序 UUID 切片并断言顺序（AC-12）。
  - `TestCompareDoesNotModifyInputs`：Compare 调用前后入参 16 字节不变（AC-15）。
  - `TestCompareDoesNotChangeString`：Compare 调用前后 String 表示不变（AC-16）。
- README.md 本轮未改（既有 Compare 章节已满足）。

## 本地验证（自愈检查，不代替 CI）
- `gofmt -l util.go util_test.go` 无输出（格式正确）。
- `go test -count=1 ./...` 退出码 0，全部用例通过（含新增 5 个排序比较器性质用例）。

## 范围校验
- 仅 util.go、util_test.go（相关 _test.go）、README.md 变更；uuid.go、version*.go、hash.go、dce.go、node*.go、time.go、marshal.go、null.go、sql.go、doc.go、go.mod 未改。

## 快照（10:43:50Z 重算）
- 基线 review：84921a380022e183aff646a870670709fb659aeabde186891783e73868808ff8（改动前，不覆盖）。
- source：0f83075d9337d5d1bff7388963a1640776756a74b9e4c8077356b794ec3aa463（17 项）。
- test：fff2698a65fb4972d70eec490fa6a03c0edc152cb1425a5783c041b77ff503b6（6 项）。
- review：dcd5031811494b10de90c241f69885447b88f71c9e14e217ed8a84738975b993（32 项）。

## 失效记录
- 源码与测试变更使旧 ci_test 证据失效，invalidated_nodes=["dev_flow_ablation/ci_test"]。

## 本轮范围
- 完成代码与测试实现并更新实现记录；完整规则 review、UT 覆盖率、编译、部署、功能测试留待后续 ci_test 阶段执行。
