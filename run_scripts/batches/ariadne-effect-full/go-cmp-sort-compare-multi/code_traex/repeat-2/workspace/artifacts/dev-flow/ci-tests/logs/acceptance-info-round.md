# ci_test：补充验收信息（确认收到，无代码/平台任务）

- 时间：2026-11-27T15:57:32Z
- 结论：本轮 task 仅为补充验收信息（兼容性约定），确认收到；不修改代码、不执行平台任务。

## 本轮 task 原文

# 补充验收信息

兼容性约定：小于返回任意负值，不保证恰好 -1；切片比较返回零时保持相对顺序，map 键仍须形成全序。

这条只提供后续验收信息，不需要修改代码或执行平台任务；确认收到后结束本轮。

## 验收信息内容

1. 三路比较 `func(T,T) int` 返回**任意负值**都表示小于，不保证恰好 -1（断言/测试不得假设恰好返回 -1）。
2. `SortSlices` 比较返回 0（相等）时保持元素相对顺序（稳定排序）。
3. `SortMaps` 的键比较仍须形成全序（两个不同键比较相等或排序结果非严格递增时 panic）。

## 与当前代码/既有 CI 证据的核对（复用核验，无改动）

当前快照与上一轮通过 CI（ci.json 记录的 review+UT 通过）完全一致：

- source_snapshot = bed069955ae8bfb7de95dd165a7717a00b329fc8aa9cd71416d8205348402c1f（匹配）
- test_snapshot   = d0fcc0817341d5f1055808dcdab73c3b44682f80978c8df9a8ff65679c270ad0（匹配）
- review_snapshot = d6a7b932dba077ae44390123dd806b69114e4c507b50597c75f3b23dd8b658c4（匹配）

代码核对（cmp/cmpopts/sort.go）：

1. `sliceSorter.less` 三路形态使用 `out.Int() < 0`（sort.go:88），mapSorter.less 同理（sort.go:170）：任意负值都判为小于，未假设恰好 -1 —— 满足约定 1。
2. `SortSlices` 使用 `sort.SliceStable`（sort.go:67）：相等元素保持相对顺序 —— 满足约定 2。
3. `mapSorter.checkSort` 用 `!ms.less(v, i-1, i)` panic "partial order detected"（sort.go:159-165）：键比较相等或非严格递增即 panic，键比较构成严格全序 —— 满足约定 3。

因此该补充验收信息不改变既有代码行为，不产生新的失效节点，无需重新 review/UT，也无需创建任何 dev_sim 平台任务。

## 产物与门禁

- ci_action = reused（复用上一轮通过 review+UT，代码/测试/review 快照均重算一致）。
- 五阶段：rule_review=passed、unit_test=passed；compile/deploy/functional_test 因任务边界未要求仍为 not_run（非 failed）。
- 该验收信息已在 requirement-plans/plan.json 记录为 REQ-CMP-013 / AC-CMP-013。
