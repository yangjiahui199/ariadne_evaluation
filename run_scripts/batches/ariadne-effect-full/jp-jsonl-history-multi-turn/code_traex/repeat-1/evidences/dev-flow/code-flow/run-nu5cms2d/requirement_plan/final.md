完成。

本轮 dev_flow/requirement_plan 已执行完毕，并已核验通过、原子发布固定结果文件。

**发布的最小结果**（`artifacts/dev-flow/requirement-plans/result.json`）：
```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```
- `ab_required=false`、`cd_required=false`：本轮任务明确「不需要执行 AB、CD」。

**业务产物更新**（plan-0001 原地 updated，未新建计划）：
- `input.json`：记录本轮 task。
- `plan.json` / `plan.md`：新增 REQ-022..REQ-029 及 ACC-022..ACC-029、TODO-019..TODO-021，细化 REQ-013 退出码契约、扩展 REQ-008/ACC-008；新增 `expression_entry` 约束、扩展可修改范围加入 README.md；`invalidated_nodes=["implement","ci_test"]`。
- 核心需求分解：
  - REQ-022/023：位置表达式、`-e/--expr-file` 在 `--jsonl` 下分别可用
  - REQ-024/025/026/027：双入口、表达式语法错误、`--ast` 组合、实际开启的 `--unquoted` 组合均报用法错误退出 1；`--unquoted=false` 不算开启、旧 CLI 不变
  - REQ-028：更新 README（输入方式/流式输出/空白行/字节长度限制/stop-skip/退出码 0/1/2/3）
  - REQ-029：补充对应测试
- `gate.json`：五项门禁全部 passed（requirements_complete、acceptance_traceable、todos_traceable、dependencies_valid、policy_preserved）。
- `changes.jsonl`：追加本轮变更记录；`source-files.json`：记录读取的 jp.go/jsonl.go/jsonl_test.go/README.md 等；`logs/05-expression-entry.md`：本轮分析与自愈记录。

前置核验：`prepare/installation.json` 已 succeeded（cli 与三处 skill installed=true、`cli.snapshot_supported=true`），已有证据无需重检。

注：本轮为 requirement_plan 阶段，只完成需求分析与计划更新及五项门禁，不执行实现、`go test` 或 CI；这些已规划为 TODO-019..021（implement）与 TODO-007（ci_test）交给后续阶段执行。