完成。

已执行 `dev_flow/requirement_plan` 阶段并核验通过，固定结果文件已写入：

`artifacts/dev-flow/requirement-plans/result.json` → `{"conclusion": "succeeded", "ab_required": false, "cd_required": false}`

本轮产出（均为业务产物，非 result.json 必填字段）：

- `input.json` — 记录本次对接背景（首条，仅背景，不改代码、不启动外部任务）
- `plan.json` / `plan.md` — 首次创建主计划（plan_action=created）
  - REQ-1：写入方法返回的 `n` 必须按真实字节计入彩色前缀与复位序列
  - AC-1~AC-4：启用/禁用两路径的 n 口径、Fprintln/Println 回归、输出序列不变
  - TODO：`TODO-IMPL-1`（修 Fprint/Print/Fprintf/Printf）、`TODO-TEST-1`（加字节计数测试）、`TODO-DOC-1`（GoDoc）、`TODO-CI-1`（ci_test）
  - 约束：仅限 color.go 写入方法、`*_test.go`、公开 GoDoc/README；禁改 go.mod/go.sum/color_windows.go 等；不改依赖与低阶公开方法签名
- `source-files.json` — 读取材料与关键定位记录
- `gate.json` — 五项门禁全部 passed
- `logs/analysis.log`、`changes.jsonl` — 分析与调整记录

调度决定：`ab_required=false`、`cd_required=false`（本次需求未要求实验或发布）。

补充说明（供后续 implement/ci_test 参考）：当前 shell 环境存在 `NO_COLOR=1`，会导致依赖全局 `NoColor` 的既有测试（`TestColor`、`Test_noColorIsSet`）失败；在 `NO_COLOR` 未设置时 `go test ./...` 通过。新增测试需用实例级 `EnableColor()/DisableColor()` 控制颜色开关以保证鲁棒。