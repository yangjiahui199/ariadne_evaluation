# requirement_plan 分析与自检记录

时间：2026-11-27T18:39:23Z
plan_action：updated（已有计划需修改：将上一轮「仅文档说明」范围调整为「复核累计交付」纯 review）

## 1. 输入与既有产物

- 本次 task：针对本轮「复核累计交付」更新有效需求计划——将范围固化为对 go-cmp 中 SortSlices/SortMaps 累计交付的逐项一致性核对，覆盖六条历史固化行为要点；明确为纯 review（未发现缺陷时不得新增功能或非必要改动，仅在发现缺陷时于允许范围内修复）；验收与 CI 固化为本地 rule review 通过 + `go test -count=1 ./...` 保存命令/退出码/结果后结束本轮，仅 review 与 UT，不执行模拟编译/部署/功能测试/AB/CD，全程无需人工确认；保留允许范围（sort.go / func.go / 相关 cmp/cmpopts 测试；go.mod 仅在工具链确需时升 1.21 不加依赖）与既有有效需求 REQ-1..REQ-14 不丢失。
- 已有 `artifacts/dev-flow/requirement-plans/plan.json`（五轮累积：功能实现 + SortMaps 扩展 + 输入校验保护 + 回归验收 + 文档说明），本次在原计划上修改，不另建计划、不另建 plan ID。
- prepare 前置：`artifacts/dev-flow/prepare/installation.json` 已存在且 installed=true、snapshot_supported=true，不重新现场检查。

## 2. 需求分析

- 六条历史固化行为要点与既有需求映射：要点(1) 两种允许签名 → REQ-1/REQ-7；要点(2) 三路比较方向（任意负值不保证 -1）→ REQ-1/REQ-7/REQ-13；要点(3) 切片稳定排序 → REQ-2；要点(4) map 键全序 → REQ-14（兼 REQ-7/AC-9）；要点(5) 既有 bool less 语义不变 → REQ-4/REQ-10；要点(6) 错误签名与类型化 nil 拒绝 → REQ-11/REQ-12。因此六条要点已由 REQ-1..REQ-14 承接，本轮为核对而非新增功能需求。
- 本轮缺口：需要一个「复核活动」需求——逐项核对六条要点 + 改动/边界/回归测试/用户可见说明一致（新增 REQ-16）；以及「纯 review」的范围/修复边界需求（将原 REQ-15「仅文档说明」改写为「纯 review、允许范围仅限既定文件」）。
- REQ-5 原含「当前文档说明轮次范围进一步收窄为仅 sort.go 公开 GoDoc 说明」字样，本轮范围回扩为允许范围（三文件），故更新 REQ-5 去掉该收窄表述并指向 REQ-15/REQ-16。
- REQ-6 标题由「本地 review」改为「本地 rule review」，statement 补充「含纯 review 轮次」，与 task 措辞一致。
- 无 AB/CD 需求，不生成 AB/CD TODO。

## 3. 计划修改

- 新增 REQ-16（逐项一致性核对累计交付：六条要点 + 改动/边界/回归测试/用户可见说明一致）。
- 更新 REQ-15：由「范围仅文档说明」改为「复核轮次范围：纯 review，允许范围仅限既定文件，未发现缺陷时不得新增功能或非必要改动，仅在发现缺陷时于允许范围内修复」。
- 更新 REQ-5：去掉「仅文档说明收窄」表述，改为实现阶段与复核轮次均允许三文件范围，并指向 REQ-15/REQ-16。
- 更新 REQ-6：标题与 statement 对齐「本地 rule review」「含纯 review 轮次」。
- 新增 AC-20（REQ-16：review 报告逐项核对六条要点并确认改动/边界/回归测试/说明一致）；更新 AC-18（REQ-15：纯 review 修复边界）；更新 AC-19（REQ-6：本地 rule review + go test 保存命令/退出码/结果）。
- 新增 TODO-15（implement，纯 review 逐项核对，仅在发现缺陷时于允许范围内修复）、TODO-16（ci_test，本地 rule review + `go test -count=1 ./...` 保存命令/退出码/结果）。
- constraints：allowed_paths 由 `cmp/cmpopts/sort.go` 回扩为三文件；forbidden_paths 更新为「允许文件之外任何文件 + cmp 包根目录 + go.mod/go.sum（除工具链确需升 1.21 不加依赖）」；behavior_policy 更新为纯 review + 六条要点一致性 + 修复边界；verification_scope 更新为「本地 rule review + UT」。
- 保留未受影响内容与稳定 ID：REQ-1..REQ-4、REQ-7..REQ-14（除 REQ-5/REQ-6/REQ-15 更新外）、AC-1..AC-17、TODO-1..TODO-14、plan_id 均不变；更新 summary、updated_at、source-files.json 各文件条目。

## 4. 五项门禁自检（程序化校验通过）

- requirements_complete=passed：REQ-1..REQ-16 覆盖全部要求，REQ-1..REQ-14 全部保留，无 AB/CD 需求。
- acceptance_traceable=passed：AC-1..AC-20 均映射到需求，REQ-1..REQ-16 均被至少一条 AC 覆盖；无悬空 requirement 引用。
- todos_traceable=passed：TODO-1..TODO-16 均带 requirement_ids/acceptance_ids；每条 AC 均被至少一个 TODO 覆盖；无悬空引用。
- dependencies_valid=passed：TODO 依赖引用均有效、无环、顺序可执行（TODO-15 无依赖，TODO-16 → TODO-15）。
- policy_preserved=passed：保留 bool less 语义、错误签名/类型化 nil 拒绝、展平契约、cmp.Comparer 机制、GoDoc 正确性；allowed_paths 回扩与用户保留的允许范围一致；未放宽验收（仍仅 rule review + UT）；未新增 AB/CD。

## 5. 产物

- input.json / plan.json / plan.md / source-files.json / gate.json / changes.jsonl / result.json 已写入 `artifacts/dev-flow/requirement-plans/`。
- result.json：plan_action=updated，invalidated_nodes=[dev_flow/implement, dev_flow/ci_test]；changes.jsonl 追加本轮需求调整记录。
- 本地 rule review 与 `go test -count=1 ./...` 属后续 ci_test 阶段（TODO-16），本 Node 不执行。
