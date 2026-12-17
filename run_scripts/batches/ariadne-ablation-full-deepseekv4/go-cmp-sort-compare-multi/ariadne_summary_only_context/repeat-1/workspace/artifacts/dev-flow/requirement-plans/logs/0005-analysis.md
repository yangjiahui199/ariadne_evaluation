# 0005 需求分析：公开 GoDoc 补充说明（cmp/cmpopts/sort.go）

- 时间：2026-12-04
- 结论：修改原计划（plan_action=updated），门禁五项全部通过。

## 复用 / 修改判定

现有 plan.json 已覆盖 SortSlices/SortMaps 双签名兼容（REQ-1..REQ-10）与回归测试（REQ-11），且 implement（implementation.json 中 TODO-1..TODO-6/TODO-8..TODO-10 已 implemented）与 ci_test（rule_review、unit_test 均 passed，go test -count=1 ./... 退出码 0）已完成。本轮 task 提出全新范围的公开 GoDoc 补充说明，属语义新增，选择「修改」：

1. 仅修改 cmp/cmpopts/sort.go 的公开 GoDoc 注释，不新增功能、不改动功能代码。
2. 需覆盖 5 个要点：新行为/边界条件/兼容用法示例、两种允许签名说明、负值=升序方向、SortSlices 稳定排序、SortMaps 全序要求。
3. 验收仅限本地 review + go test -count=1 ./...；不执行模拟编译、部署、功能测试、AB 或 CD；不生成 AB/CD TODO。

既有 REQ-1..REQ-11、ACC-1..ACC-9、TODO-1..TODO-10 语义仍有效（作为 GoDoc 描述的行为依据与已完成的实现/测试记录），予以保留；仅追加 GoDoc 相关项，稳定 ID 不变。

## 本次调整

- 需求：新增 REQ-12（新行为/边界条件/兼容用法示例）、REQ-13（两种签名说明）、REQ-14（负值=升序）、REQ-15（SortSlices 稳定排序）、REQ-16（SortMaps 全序）、REQ-17（变更范围仅限公开 GoDoc + 验收仅 review/go test + 无 AB/CD）。
- 验收：新增 ACC-10..ACC-15，逐项映射 REQ-12..REQ-17，均给出本地 review 或 go test 的可执行验证方式。
- TODO：新增 TODO-11（SortSlices GoDoc 补充）、TODO-12（SortMaps GoDoc 补充）、TODO-13（ci_test：review + go test 验收并保存证据）；TODO-13 depends_on TODO-11/TODO-12。
- 约束：allowed_files 收窄为 ["cmp/cmpopts/sort.go"]，新增 change_scope_note 说明仅公开 GoDoc 注释；forbidden 追加「不新增功能/不改功能代码、不修改其他源文件、不给与实现矛盾的说明」；policy 追加 no_compile；保留向后兼容、展平契约、无新依赖、无外部服务、不跳过旧用例、不放宽断言。

## 门禁自检

- requirements_complete：REQ-1..REQ-17 覆盖累计全部有效需求，REQ-12..REQ-17 一一对应本轮 5 个要点与约束。
- acceptance_traceable：ACC-10..ACC-15 均关联 requirement_refs 并映射到本轮 TODO；既有 ACC-1..ACC-9 保持。
- todos_traceable：TODO-11..TODO-13 依赖无环；REQ-12..REQ-17 被 TODO-11/TODO-12/TODO-13 引用。
- dependencies_valid：无新增依赖，仅补充 GoDoc 注释；验收仅本地 review + go test，无真实外部服务。
- policy_preserved：未生成 AB/CD TODO；仅 review 与单元测试；变更范围仅限公开 GoDoc，不新增功能、不改功能代码。

## 失效声明

本轮调整使既有 implement 与 ci_test 证据需按新增 GoDoc 变更重验，output.invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]。
