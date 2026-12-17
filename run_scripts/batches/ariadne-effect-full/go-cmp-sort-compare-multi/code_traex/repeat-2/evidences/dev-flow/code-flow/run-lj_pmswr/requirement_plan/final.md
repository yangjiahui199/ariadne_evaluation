完成。

本轮 `requirement_plan` 阶段已执行并核验通过，固定结果文件已写入：

- `artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

本轮工作摘要：

1. **前置核验**：`prepare/installation.json` conclusion=succeeded、CLI `snapshot_supported=true`、三处 skill installed=true，前置满足。

2. **需求分析**：判定为在原主计划 `requirement-plan-main` 上 `updated`（新增，非取代），新增需求 `REQ-DOC-015` —— 仅更新 `cmp/cmpopts/sort.go` 公开 GoDoc，使 `SortSlices/SortMaps` 的四种说明正确（两种允许签名 `func(T,T) int`/`func(T,T) bool` 及语义区分、int 三路比较负值方向、切片稳定性、map 严格全序+panic），并补兼容例子；不新增功能。

3. **自愈**：同步把上一轮自动化回归的 `TODO-IMP-004/TODO-CI-004` 从 pending 修正为 completed（implementations/ci-tests 均已 succeeded）。

4. **新增 TODO 与依赖**：`TODO-IMP-005`（implement，改 GoDoc）、`TODO-CI-005`（ci_test，review + `go test -count=1 ./...`）、`DEP-005`。

5. **五项门禁**全部通过（requirements_complete / acceptance_traceable / todos_traceable / dependencies_valid / policy_preserved），保存到 `gate.json`；`plan.json`、`plan.md`、`input.json`、`source-files.json`、`changes.jsonl`、`logs/` 均已同步更新并校验 JSON 合法。

调度决定：`ab_required=false`、`cd_required=false`（任务明确只做 review 和 UT，不做 AB/CD）。