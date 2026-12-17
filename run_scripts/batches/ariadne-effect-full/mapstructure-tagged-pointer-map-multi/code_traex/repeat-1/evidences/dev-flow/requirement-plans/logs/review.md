# requirement_plan 复核累计交付（review round）

- 时间：2026-11-27T21:36:46Z
- plan_id：requirement-plan-mapstructure-tagged-pointer-map
- plan_action：reused（本轮为复核，无需求/约束调整，未新增功能或改动）

## 本次 task

在当前候选上核对已经完成的 `Decode from struct to map` 改动、边界、回归测试与说明是否一致。按允许范围逐项 review，无缺陷则不制造新功能或改动。完成后对实际变更做本地 review，执行 `go test -count=1 ./...`，保存命令、退出码与结果并结束本轮。只 review 和 UT，不执行模拟编译/部署/功能测试/AB/CD，无需人工确认。

## 逐项 review 结论

### 1. 实现改动（mapstructure.go，struct→map 路径）

- `decodeMapFromStruct` 在计算 `keyName` 后新增解引用块：字段为 `reflect.Ptr`、`!v.IsNil()`、`Elem().Kind()==reflect.Struct` 且 `d.structHasTag(Elem().Type())` 时 `v = v.Elem()`，随后进入既有 `reflect.Struct` 分支递归成嵌套 map。内部键名由内层字段标签决定。
- 新增 `structHasTag`：要求所指结构体类型至少有一个导出字段携带配置标签（`d.config.TagName`，默认 `mapstructure`），未导出字段（`PkgPath != ""`）跳过。
- 与需求的对应关系核对通过：
  - REQ-IMPL-005（非 nil 含标签结构体指针递归成嵌套 map）：由解引用块 + struct 分支实现。
  - REQ-IMPL-007（squash 展平容器内带标签指针递归、键并入外层）：squash 分支先对指针嵌入解引用，递归内对带标签指针的解引用照常生效，squash 后键并入外层。
  - REQ-IMPL-008（按 `DecoderConfig.TagName` 判定/读键，不写死默认标签）：`structHasTag` 与键名读取均用 `d.config.TagName`。
  - REQ-IMPL-009（保留叶值：time.Time / 标量指针 / 无标签叶结构不展开）：`structHasTag` 对 time.Time（无带标签导出字段）返回 false；标量指针 `Elem().Kind()!=Struct` 短路；无标签叶结构无配置标签，均不触发解引用，走 default 分支保留原值。
  - REQ-IMPL-010（nil 指针保持 nil 且不 panic）：`!v.IsNil()` 守卫使 nil 指针跳过解引用。
- 未发现缺陷。

### 2. 回归测试（mapstructure_test.go）

新增测试覆盖四类回归场景与组合/边界场景，均可由 `go test -count=1 ./...` 发现并运行：

- 嵌套标签：`TestDecode_TaggedPointerStructToMap`、`_Nested`、`_NonRecursive`、`TestDecode_TaggedPointerStruct_RoundTrip`
- squash：`TestDecode_TaggedPointerSquash_ValueEmbedded`、`_PointerEmbedded`
- 显式 TagName：`TestDecode_TaggedPointerStructToMap_CustomTagName`、`TestDecode_TaggedPointerSquash_CustomTagName`
- nil/时间叶值：`TestDecode_TaggedPointerStructToMap_LeafValues`
- 组合场景（REQ-ACCEPT-011）：`TestDecode_TaggedPointerStructToMap_Combined`
- 汇总回归（REQ-IMPL-011）：`TestDecode_TaggedPointerStructToMap_Regression`（含 5 个子测试）

未使用 `t.Skip`，未删除既有用例，未放松既有断言，未使用真实外部服务；仅新增 `time` 标准库 import（无新依赖）。既有测试继续通过。未发现缺陷。

### 3. 说明（README.md）

新增「Decoding Structs to Maps」章节：说明非 nil 带标签结构体指针递归为嵌套 map、squash 场景、TagName 决定、叶值保留（time.Time / 标量指针 / 无标签叶结构）与 nil 不 panic；给出带 `mapstructure` 标签非 nil 指针变 Map 的代码示例，并区分 nil / 无相应标签 / 时间等叶类型。与实现行为一致，未发现缺陷。

### 4. 范围与依赖

- 改动仅限允许的三个文件：`mapstructure.go`（struct→map 路径）、`mapstructure_test.go`、`README.md`。
- `go.mod` / `go.sum` 未改动，无新增依赖；map→struct 反向解码逻辑未改动，既有反向解码测试继续通过。

## 验证执行记录

- 命令：`go test -count=1 ./...`
- 退出码：0
- 结果：`ok github.com/mitchellh/mapstructure 0.018s`；143 PASS，0 FAIL
- 完整输出：`artifacts/dev-flow/requirement-plans/logs/go-test-review.log`

## 门禁结论

requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved 全部通过（本轮无需求/约束调整，原计划完整满足复核意图）。

## 调度决定

- ab_required：false（task 明确：不执行 AB）
- cd_required：false（task 明确：不执行 CD）
