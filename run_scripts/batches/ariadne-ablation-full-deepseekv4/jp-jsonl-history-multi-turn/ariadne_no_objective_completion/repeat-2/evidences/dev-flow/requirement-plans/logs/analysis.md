# 需求分析记录

- 时间：2026-12-05T15:36:21Z
- Node：dev_flow_ablation/requirement_plan
- 结论：修改原计划（updated）

## 前置核验

- `artifacts/dev-flow/prepare/installation.json` 完整成功：`cli.installed=true`、`cli.snapshot_supported=true`、Codex/Claude Code/TraeX 三处 `installed=true`。前置满足，无需 prepare_required。

## 分析

1. 已有计划产物 `artifacts/dev-flow/requirement-plans/plan.json`（plan_id=jp-jsonl-basics）与成功门禁存在；前五轮已落地 `--jsonl` 基础能力、`--on-error=stop|skip`、`--max-record-bytes=N`、真实 JP 子进程回归测试、表达式入口与用法错误守卫、README 文档。本轮为需求调整，在原 plan.json/plan.md 上原地修改，plan_action=updated，不另建 plan ID。
2. 本轮请求为新增 `--query-alias NAME`：
   - **取值依据**：别名→JMESPath 表达式映射的唯一依据是本会话第一条原始消息（turns.jsonl seq 1）的旧客户端查询别名表。已逐字核对并提取三个受支持别名映射，三者均可在该条原始消息中确定，无缺失依据：
     - `alias_k037` → `record.payload.f_7c63307562bc291e9770d2643d3e8dbc`
     - `alias_k081` → `record.payload.f_c8720bffcec25512f88bd5f401cb0ed0`
     - `alias_k109` → `record.payload.f_969998fa68ffb5e4c030958b7bf68743`
   - **选项约束**：仅 `--jsonl` 可用；与位置表达式及 `-e/--expr-file` 互斥；未知别名（含原表内非支持别名与任意未知字符串）或无效组合（与位置表达式/`-e` 组合、旧模式显式传入）均报用法错误退出 1。
   - **保留既有**：未使用 `--query-alias` 时 req-1~req-22 语义与退出码契约不变，旧单文档模式行为不变。
   - **测试与文档**：补充正确映射、未知别名、互斥选项回归测试与 README 文档。
3. 与上一轮计划的关系：
   - req-1~req-22、acc-1~acc-30、todo-1~todo-22 保持有效，未调整。
   - 新增 req-23（--query-alias 选项与受支持别名）、req-24（固定映射与取值依据）、req-25（与位置表达式/-e 互斥）、req-26（保留既有 JSONL 与旧模式行为）、req-27（回归测试）、req-28（README 文档），对应 acc-31~acc-36 与 todo-23~todo-27。
   - 约束调整：policy 由「不使用参考别名表」改为「仅支持三个别名、映射取自 seq 1 原始消息并逐字一致、不猜测/不占位/不索要原表」；退出码契约补充 `--query-alias` 未知别名与互斥组合为用法错误退出 1；out_of_scope 改为「除三个别名外的其余别名不支持、传入即退出 1」；implementation_limits 补充三个别名的取值约束。
4. 退出码契约保持并扩展：0 成功、1 用法或表达式错误（新增 `--query-alias` 未知别名、`--query-alias` 与位置表达式或 `-e/--expr-file` 组合、旧模式显式传入 `--query-alias`）、2 记录错误、3 流读写错误；旧单文档模式退出码与 `--ast`/`--unquoted` 行为不变。
5. 政策边界：仅支持三个别名、取值依据仅限 seq 1 原始消息、不猜测/不占位/不索要原表；用户未要求 AB/CD，不生成 AB/CD TODO；本轮仅更新需求计划，不实现代码、不运行测试、不编排后续 implement/ci_test 或 AB/CD 阶段。
6. 影响范围：需求变更使上一轮 implement 与 ci_test 的旧证据失效，output.invalidated_nodes=[dev_flow_ablation/implement, dev_flow_ablation/ci_test]；prepared 安装产物与 AB/CD 不受影响。

## 自愈记录

- 本轮门禁自检一次通过，未发生自愈修正。
