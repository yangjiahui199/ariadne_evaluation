完成。

本阶段为 `requirement_plan`（首条：仅记录对接背景），已核验前置并落盘全部业务产物与固定最小结果。

- 前置核验：`prepare/installation.json` 已 succeeded，cli 已装、`snapshot_supported=true`、三处 skill 已装，无需补 prepare。
- 计划动作：`created`，建立主计划 `rp-jmespath-cache-eviction-race`，记录有效需求 `req-cache-eviction-race`（并发缓存淘汰竞争不得影响表达式结果）及对应验收、`cstr-scope`/`cstr-deps-unchanged` 约束、`dep-prepare` 依赖；本轮未要求实现/AB/CD，TODO 为空。
- 五项门禁全通过（`gate.json`）。
- 未修改任何业务代码。

固定结果已写入 `artifacts/dev-flow/requirement-plans/result.json`：

```json
{"conclusion": "succeeded", "ab_required": false, "cd_required": false}
```